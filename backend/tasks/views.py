# backend/tasks/views.py
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import datetime, date
import json

# Helpers
def parse_date(d):
    if not d:
        return None
    if isinstance(d, (date, datetime)):
        return d
    try:
        return datetime.fromisoformat(str(d)).date()
    except Exception:
        try:
            y, m, day = map(int, str(d).split("T")[0].split("-"))
            return date(y, m, day)
        except Exception:
            return None

def clamp(v, a=0.0, b=1.0):
    try:
        v = float(v)
    except Exception:
        v = 0.0
    return max(a, min(b, v))

def compute_components(task):
    today = timezone.localdate()
    due = parse_date(task.get("due_date") or task.get("due") or task.get("dueDate"))
    days = None
    if due:
        days = (due - today).days
    # urgency: closer the due date -> higher (1.0 max). If overdue -> 1.0
    if days is None:
        urgency = 0.0
    else:
        urgency = 1.0 if days <= 0 else clamp(1.0 - (days / 30.0))
    # importance 1..10 -> 0..1
    importance_raw = task.get("importance") or 0
    try:
        importance = clamp(float(importance_raw) / 10.0)
    except Exception:
        importance = 0.0
    # effort: lower hours -> higher score (quick wins)
    est = task.get("estimated_hours") or task.get("estimatedHours") or task.get("effort") or 0
    try:
        est_h = float(est)
    except Exception:
        est_h = 0.0
    effort = clamp(1.0 - (est_h / 8.0))  # 0h -> 1.0, 8h -> 0.0
    # dependency: more deps -> lower score
    deps = task.get("dependencies") or task.get("deps") or []
    try:
        dep_count = len(deps)
    except Exception:
        dep_count = 0
    dependency = clamp(1.0 - (dep_count * 0.25))  # 0 deps -> 1.0, 4+ -> 0
    return {
        "urgency": round(urgency, 4),
        "importance": round(importance, 4),
        "effort": round(effort, 4),
        "dependency": round(dependency, 4),
    }

def compute_score(components, weights=None):
    if weights is None:
        weights = {"urgency": 0.4, "importance": 0.3, "effort": 0.2, "dependency": 0.1}
    score = 0.0
    for k, w in weights.items():
        score += components.get(k, 0.0) * w
    return clamp(score)

# Endpoints
@csrf_exempt
def analyze_tasks(request):
    """
    POST /api/tasks/analyze/?strategy=<strategy>
    Body: JSON array of tasks
    Response (JS expects): { "tasks": [ { id,title,due_date,estimated_hours,importance,dependencies,score,priority_score,components, explanation}, ... ] }
    """
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    try:
        payload = json.loads(request.body.decode("utf-8") or "[]")
    except Exception as e:
        return JsonResponse({"error": "Invalid JSON", "detail": str(e)}, status=400)

    if not isinstance(payload, list):
        return JsonResponse({"error": "Expected a list of tasks"}, status=400)

    strategy = request.GET.get("strategy", "smart").lower()
    # choose weights per strategy
    if strategy == "fastest":
        weights = {"urgency": 0.2, "importance": 0.2, "effort": 0.5, "dependency": 0.1}
    elif strategy == "high_impact":
        weights = {"urgency": 0.2, "importance": 0.6, "effort": 0.1, "dependency": 0.1}
    elif strategy == "deadline":
        weights = {"urgency": 0.6, "importance": 0.2, "effort": 0.1, "dependency": 0.1}
    else:
        weights = {"urgency": 0.4, "importance": 0.3, "effort": 0.2, "dependency": 0.1}

    tasks_out = []
    for idx, t in enumerate(payload):
        tid = t.get("id") or t.get("task_id") or f"t{idx+1}"
        title = t.get("title") or t.get("name") or tid
        est = t.get("estimated_hours") or t.get("estimatedHours") or t.get("effort") or 0
        importance = t.get("importance") or 0
        deps = t.get("dependencies") or t.get("deps") or []

        comps = compute_components({
            "due_date": t.get("due_date") or t.get("due") or t.get("dueDate"),
            "importance": importance,
            "estimated_hours": est,
            "dependencies": deps
        })
        score = compute_score(comps, weights)  # 0..1
        priority_score = round(score * 10, 4)  # 0..10

        tasks_out.append({
            "id": tid,
            "title": title,
            "due_date": (t.get("due_date") or t.get("due") or t.get("dueDate") or ""),
            "estimated_hours": est,
            "importance": importance,
            "dependencies": deps,
            "score": round(score, 4),          # 0..1 (for reference)
            "priority_score": priority_score,  # 0..10 (your JS uses this)
            "components": comps,
            "explanation": f"Scored with strategy={strategy}"
        })

    # sort by score desc so frontend receives ordered list (optional)
    tasks_sorted = sorted(tasks_out, key=lambda x: x.get("score", 0), reverse=True)
    return JsonResponse({"tasks": tasks_sorted}, status=200)


@csrf_exempt
def suggest_tasks(request):
    """
    POST /api/tasks/suggest/?strategy=<strategy>
    Response (JS expects): { "suggestions": [ { task: {id,title}, reasons: [...], score: 0.74 }, ... ] }
    """
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    try:
        payload = json.loads(request.body.decode("utf-8") or "[]")
    except Exception as e:
        return JsonResponse({"error": "Invalid JSON", "detail": str(e)}, status=400)

    if not isinstance(payload, list):
        return JsonResponse({"error": "Expected a list of tasks"}, status=400)

    strategy = request.GET.get("strategy", "smart").lower()
    # reuse the same weight selection as analyze_tasks
    if strategy == "fastest":
        weights = {"urgency": 0.2, "importance": 0.2, "effort": 0.5, "dependency": 0.1}
    elif strategy == "high_impact":
        weights = {"urgency": 0.2, "importance": 0.6, "effort": 0.1, "dependency": 0.1}
    elif strategy == "deadline":
        weights = {"urgency": 0.6, "importance": 0.2, "effort": 0.1, "dependency": 0.1}
    else:
        weights = {"urgency": 0.4, "importance": 0.3, "effort": 0.2, "dependency": 0.1}

    scored = []
    for t in payload:
        comps = compute_components({
            "due_date": t.get("due_date") or t.get("due") or t.get("dueDate"),
            "importance": t.get("importance"),
            "estimated_hours": t.get("estimated_hours") or t.get("estimatedHours") or t.get("effort"),
            "dependencies": t.get("dependencies") or t.get("deps") or []
        })
        sc = compute_score(comps, weights)
        scored.append({"task": t, "score": sc, "components": comps})

    # pick top N
    top = sorted(scored, key=lambda x: x["score"], reverse=True)[:5]

    suggestions = []
    for item in top:
        t = item["task"]
        comps = item["components"]
        reasons = []
        if comps.get("urgency", 0) >= 0.7:
            reasons.append("High urgency")
        if comps.get("importance", 0) >= 0.7:
            reasons.append("High importance")
        if comps.get("effort", 0) >= 0.7:
            reasons.append("Quick win (low effort)")
        if item["score"] >= 0.8:
            reasons.append("Overall strong priority")
        if not reasons:
            reasons.append("Recommended based on strategy")

        suggestions.append({
            "task": {"id": t.get("id"), "title": t.get("title")},
            "reasons": reasons,
            "score": round(item["score"], 4)
        })

    return JsonResponse({"suggestions": suggestions}, status=200)

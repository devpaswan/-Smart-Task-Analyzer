"""Scoring logic for tasks.

Algorithm summary (Smart Balance):
- Urgency score: based on days until due (past-due gets high urgent weight)
- Importance score: normalized importance (1-10)
- Effort score: low effort -> higher quick-win bonus
- Dependency score: tasks that block others (appear in others' dependencies) get extra weight

Final score is a weighted sum. We expose three strategies by altering weights.
"""
from datetime import datetime, timezone
from dateutil import parser

DEFAULT_WEIGHTS = {
    'urgency': 0.40,
    'importance': 0.30,
    'effort': 0.15,
    'dependency': 0.15,
}

def parse_date(datestr):
    try:
        return parser.isoparse(datestr).astimezone(timezone.utc)
    except Exception:
        return None

def detect_circular_dependencies(tasks):
    # tasks: dict id -> dependencies(list)
    graph = {tid: set(deps or []) for tid, deps in tasks.items()}
    visited = {}

    def dfs(node, stack):
        if node in visited:
            return visited[node]
        visited[node] = False
        stack.add(node)
        for nei in graph.get(node, []):
            if nei not in graph:
                continue
            if nei in stack:
                return True
            if dfs(nei, stack):
                return True
        stack.remove(node)
        visited[node] = False
        return False

    for n in graph:
        if dfs(n, set()):
            return True
    return False

def score_task(task, all_tasks_map, weights=DEFAULT_WEIGHTS, now=None):
    # task: dict fields
    if now is None:
        now = datetime.now(timezone.utc)

    # parse due date
    due = parse_date(task.get('due_date'))
    # Urgency: more urgent if due sooner. If past due, high urgency.
    if due is None:
        # missing or invalid date -> neutral urgency
        urgency = 0.5
    else:
        days = (due - now).total_seconds() / 86400.0
        if days < 0:
            # past due: urgency grows as overdue increases (cap)
            urgency = min(1.5, 1.0 + (-days / 30.0))
        else:
            # map days to 0..1 where 0 days -> 1, 30+ days -> ~0
            urgency = max(0.0, 1.0 - (days / 30.0))

    # Importance: 1..10 -> 0..1
    importance_raw = task.get('importance') or 1
    importance = max(1, min(10, importance_raw)) / 10.0

    # Effort: lower estimated_hours -> higher quick-win score
    est = task.get('estimated_hours')
    try:
        est_val = float(est)
    except Exception:
        est_val = 4.0
    # map effort to 0..1 where 0 hours -> 1 (ideal quick win), 8+ -> 0
    effort = max(0.0, 1.0 - (est_val / 8.0))

    # Dependency: count how many tasks this one blocks
    tid = task.get('id')
    blocks = 0
    for other in all_tasks_map.values():
        deps = other.get('dependencies') or []
        if tid and tid in deps:
            blocks += 1
    # normalize blocks into 0..1 (assume 0..5 range)
    dependency = min(1.0, blocks / 5.0)

    # Weighted sum
    score = (
        weights['urgency'] * urgency +
        weights['importance'] * importance +
        weights['effort'] * effort +
        weights['dependency'] * dependency
    )

    return round(score, 4), {
        'urgency': round(float(urgency),4),
        'importance': round(float(importance),4),
        'effort': round(float(effort),4),
        'dependency': round(float(dependency),4),
    }

def analyze_tasks(tasks, strategy='smart'):
    # tasks: list of dict
    # Build id->task map
    id_map = {}
    for i, t in enumerate(tasks):
        tid = t.get('id') or str(i)
        id_map[tid] = dict(t)
        id_map[tid]['id'] = tid

    # Detect circular dependencies
    deps_map = {tid: id_map[tid].get('dependencies') or [] for tid in id_map}
    circular = detect_circular_dependencies(deps_map)

    # choose weights based on strategy
    if strategy == 'fastest':
        weights = {'urgency': 0.25, 'importance': 0.15, 'effort': 0.50, 'dependency': 0.10}
    elif strategy == 'high_impact':
        weights = {'urgency': 0.20, 'importance': 0.60, 'effort': 0.10, 'dependency': 0.10}
    elif strategy == 'deadline':
        weights = {'urgency': 0.70, 'importance': 0.15, 'effort': 0.05, 'dependency': 0.10}
    else:  # smart
        weights = DEFAULT_WEIGHTS

    now = datetime.now(timezone.utc)

    results = []
    explanations = {}
    for tid, task in id_map.items():
        s, comp = score_task(task, id_map, weights=weights, now=now)
        task_out = dict(task)
        task_out['score'] = s
        task_out['components'] = comp
        results.append(task_out)
        explanations[tid] = comp

    # sort by score desc
    results.sort(key=lambda x: x['score'], reverse=True)

    return {
        'circular_dependencies': circular,
        'strategy': strategy,
        'results': results,
    }

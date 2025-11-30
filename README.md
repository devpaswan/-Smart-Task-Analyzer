# Smart Task Analyzer

## Overview
This project implements the Singularium internship assignment: an API and frontend to analyze task priority using multiple factors (urgency, importance, effort, dependencies). The API is a Django + DRF app; frontend is plain HTML/CSS/JS that calls the API.

## Setup (local)
1. Create and activate a Python virtualenv (Python 3.8+)

```bash
python -m venv venv
source venv/bin/activate    # mac/linux
venv\Scripts\activate     # windows
```

2. Install backend requirements

```bash
pip install -r backend/requirements.txt
```

3. Run migrations and start server

```bash
cd backend
python manage.py migrate
python manage.py runserver
```

4. Open `frontend/index.html` in your browser (or serve it via a static server). The frontend expects the backend at the same origin; for local dev you can open the HTML file and change `fetch('/api/tasks/analyze/')` to `fetch('http://127.0.0.1:8000/api/tasks/analyze/')`.

## API
- `POST /api/tasks/analyze/?strategy=smart|fastest|high_impact|deadline`
  - Accepts JSON array of tasks (see example below) and returns scored, sorted tasks.
- `POST /api/tasks/suggest/` behaves similarly and returns top-3 suggestions with explanations.

Example task item:
```json
{
  "id": "1",
  "title": "Fix login bug",
  "due_date": "2025-11-30",
  "estimated_hours": 3,
  "importance": 8,
  "dependencies": []
}
```

## Algorithm (short)
The scoring function computes normalized sub-scores for urgency, importance, effort (quick wins), and dependency (how many tasks this task blocks). These are combined via weighted sum; weights vary by strategy. The code and a 300–500 word explanation for the README body are included in `backend/tasks/scoring.py` and documented inline.

## Tests
Run tests:

```bash
cd backend
python manage.py test tasks
```

## Design decisions & future improvements
- I kept tasks in-memory for this assignment to simplify API and focus on scoring algorithm. Persisting to DB is straightforward if needed.
- Circular dependency detection implemented via DFS and flagged in responses.
- Future: add dependency graph visualization, holiday/weekend-aware urgency, and a learning system to adjust weights.

from django.test import TestCase
from .scoring import analyze_tasks

class ScoringTests(TestCase):
    def test_basic_ranking(self):
        tasks = [
            {"id":"t1","title":"A","due_date":"2025-11-30","estimated_hours":1,"importance":5,"dependencies":[]},
            {"id":"t2","title":"B","due_date":"2025-12-15","estimated_hours":8,"importance":9,"dependencies":[]},
        ]
        out = analyze_tasks(tasks)
        self.assertEqual(len(out['results']),2)
        # ensure t1 or t2 present and scores are numbers
        for r in out['results']:
            self.assertIn('score', r)

    def test_circular_detection(self):
        tasks = [
            {"id":"1","title":"A","due_date":"2025-11-30","estimated_hours":1,"importance":5,"dependencies":["2"]},
            {"id":"2","title":"B","due_date":"2025-11-29","estimated_hours":2,"importance":6,"dependencies":["1"]},
        ]
        out = analyze_tasks(tasks)
        self.assertTrue(out['circular_dependencies'])

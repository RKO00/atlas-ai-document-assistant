import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from app import main, models
from app.store import Store
from evaluation.benchmark import run_cases, score_case, summarize, replay_report
from evaluation.dataset import build_dataset


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.case = {"source": "travel.txt", "number": "500", "units": ["sar", "ريال"]}
        self.sources = [{"name": "other.txt", "number": 1}, {"name": "travel.txt", "number": 2}]

    def test_arabic_digits_and_correct_reference(self):
        scores = score_case(self.case, {"answer": "٥٠٠ ريال [٢]", "sources": self.sources})
        self.assertTrue(scores["strict_match"])
        self.assertFalse(scores["retrieval_hit_at_1"])

    def test_wrong_value_or_wrong_source_fails(self):
        wrong_value = score_case(self.case, {"answer": "SAR 1500 [2]", "sources": self.sources})
        wrong_cite = score_case(self.case, {"answer": "SAR 500 [1]", "sources": self.sources})
        self.assertFalse(wrong_value["value_match"])
        self.assertFalse(wrong_cite["citation_match"])
        self.assertFalse(wrong_value["strict_match"])
        self.assertFalse(wrong_cite["strict_match"])

    def test_citation_number_does_not_count_as_answer(self):
        case = dict(self.case, number="2")
        self.assertFalse(score_case(case, {"answer": "SAR [2]", "sources": self.sources})["value_match"])

    def test_invented_citation_fails(self):
        self.assertFalse(score_case(self.case, {"answer": "SAR 500 [2] [9]",
                                                "sources": self.sources})["citation_match"])

    def test_unknown_refusal_is_heuristic(self):
        self.assertTrue(score_case({"source": None}, {"answer": "لم يُذكر هذا في المستند."})["refusal_detected"])
        self.assertFalse(score_case({"source": None}, {"answer": "42 SAR."})["refusal_detected"])

    def test_replay_keeps_old_score_and_adds_diagnostics(self):
        _, cases = build_dataset()
        case = cases[-1]
        report = {"cases": [{"id":case["id"], "question":case["question"],
                             "language":case["language"], "expected_source":None,
                             "expected_number":None, "answer":"The evidence does not contain any information.",
                             "sources":[], "latency_seconds":2.5}]}
        rows = replay_report(report, cases)
        self.assertFalse(rows[0]["refusal_detected"])
        self.assertTrue(rows[0]["refusal_expanded_heuristic"])
        self.assertFalse(rows[0]["language_match"])
        self.assertEqual(rows[0]["latency_seconds"],2.5)
        self.assertNotIn("refusal_detected",report["cases"][0])

    def test_refusal_no_answer_can_be_given(self):
        case = {"source": None, "question": "What is the salary?"}
        scores = score_case(case, {"answer":"No answer can be given based on the provided information.", "sources":[]})
        self.assertTrue(scores["refusal_expanded_heuristic"])
        self.assertFalse(scores["refusal_detected"])

    def test_dataset_balance(self):
        docs, cases = build_dataset()
        self.assertEqual(len(docs), 20)
        self.assertEqual(len(cases), 50)
        self.assertEqual(len({c["id"] for c in cases}), 50)
        for language in ("ar", "en"):
            self.assertEqual(sum(c["language"] == language and c["source"] is not None for c in cases), 20)
            self.assertEqual(sum(c["language"] == language and c["source"] is None for c in cases), 5)


class BenchmarkIntegrationTests(unittest.TestCase):
    def test_mocked_end_to_end_atlas_api(self):
        docs, cases = build_dataset()
        doc_subset = {"travel.txt": docs["travel.txt"]}
        selected = [cases[0], cases[1], cases[-1]]
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "bench.sqlite")
            with patch.object(main, "store", store), \
                 patch.object(models, "embed", AsyncMock(side_effect=lambda texts: [[1.0, 0.0] for _ in texts])), \
                 patch.object(models, "generate", AsyncMock(side_effect=[
                     "SAR 500 [1].", "٥٠٠ ريال [1].", "لا توجد معلومات كافية."
                 ])):
                with TestClient(main.app) as client:
                    rows = run_cases(client, doc_subset, selected)
            summary = summarize(rows)
            self.assertEqual(summary["total"], 3)
            self.assertEqual(summary["errors"], 0)
            self.assertEqual(summary["strict_match"]["passed"], 2)
            self.assertEqual(summary["refusal_detected"]["passed"], 1)
            json.dumps(rows, ensure_ascii=False)

    def test_errors_count_as_failures(self):
        rows = [{"language": "en", "expected_source": "travel.txt",
                 "error": "provider offline", "latency_seconds": 0.1}]
        report = summarize(rows)
        self.assertEqual(report["errors"], 1)
        self.assertEqual(report["strict_match"], {"passed": 0, "total": 1, "rate": 0.0})


if __name__ == "__main__":
    unittest.main()

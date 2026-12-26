import unittest
from unittest.mock import patch
from evaluation.dataset import build_dataset
from evaluation.performance import paired_compare, compare_results


class PerformanceTests(unittest.TestCase):
    def test_pair_order_and_warmup_exclusion(self):
        docs, cases = build_dataset()
        chosen = cases[:2]
        calls = []
        def fake(client, case, ids, k):
            calls.append((case["id"], k))
            return {"id": case["id"], "latency_seconds": 1.0}
        with patch("evaluation.performance.index_documents", return_value=["one"]) as index, \
             patch("evaluation.performance.ask_case", side_effect=fake):
            rows = paired_compare(None, docs, chosen)
        self.assertEqual(index.call_count, 1)
        self.assertEqual(calls, [("warmup",5),("warmup",3),
                                 (chosen[0]["id"],5),(chosen[0]["id"],3),
                                 (chosen[1]["id"],3),(chosen[1]["id"],5)])
        self.assertEqual(len(rows[5]),2)
        self.assertEqual(len(rows[3]),2)

    def test_faster_only_recommended_with_quality_preserved(self):
        pos = {"id":"pos", "language":"en","expected_source":"one","strict_match":True,
               "refusal_expanded_heuristic":False,"language_match":True,"latency_seconds":10.0}
        neg = {"id":"neg","language":"ar","expected_source":None,"refusal_expanded_heuristic":True,
               "language_match":True,"latency_seconds":10.0}
        candidate = [dict(pos,latency_seconds=8.0),dict(neg,latency_seconds=8.0)]
        result = compare_results({5:[pos,neg],3:candidate})
        self.assertEqual(result["median_latency_reduction_percent"],20.0)
        self.assertEqual(result["recommendation"],"validate_top_k_3_on_more_cases")
        candidate[0]["strict_match"]=False
        result=compare_results({5:[pos,neg],3:candidate})
        self.assertEqual(result["recommendation"],"keep_top_k_5")
        self.assertIn("pos",result["quality_regressions"])

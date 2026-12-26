"""Paired, alternating-order comparison of 5 vs 3 passages on local Ollama."""
import argparse
import json
import os
import statistics
import tempfile
from pathlib import Path

from evaluation.benchmark import ask_case, index_documents, summarize
from evaluation.dataset import build_dataset

# Four answerable cases and four no-answer cases, balanced by language.
INITIAL_IDS = ("travel_en", "travel_ar", "remote_en", "remote_ar",
               "unknown_1_en", "unknown_1_ar", "unknown_3_en", "unknown_3_ar")


def stage_summary(rows):
    valid = [row for row in rows if "error" not in row]
    result = summarize(rows)
    keys = ("embedding_seconds", "search_seconds", "generation_seconds",
            "rag_total_seconds", "context_characters", "retrieved_passages")
    for key in keys:
        values = [r["performance"][key] for r in valid
                  if key in r.get("performance", {})]
        result["median_" + key] = round(statistics.median(values), 6) if values else None
    if valid:
        # Empirical nearest-rank 90th percentile, descriptive only on this small sample.
        import math
        ordered = sorted(r["latency_seconds"] for r in valid)
        result["p90_latency_seconds"] = ordered[math.ceil(.9 * len(ordered))-1]
    else:
        result["p90_latency_seconds"] = None
    return result


def paired_compare(client, documents, cases):
    doc_ids = index_documents(client, documents)
    # Warm both settings once; do not count warm-up in measured cases.
    warm = dict(cases[0], id="warmup", question="What does the annual leave policy state?")
    for k in (5, 3):
        result = ask_case(client, warm, doc_ids, k)
        if "error" in result:
            raise RuntimeError("Warmup failed: " + result["error"])
    groups = {5: [], 3: []}
    for index, case in enumerate(cases):
        for k in ((5, 3) if index % 2 == 0 else (3, 5)):
            row = ask_case(client, case, doc_ids, k)
            groups[k].append(row)
            print(f"top_k={k} {case['id']}: {row['latency_seconds']}s", flush=True)
    return groups


def compare_results(groups):
    baseline, candidate = groups[5], groups[3]
    reports = {k: stage_summary(rows) for k, rows in groups.items()}
    before = reports[5]["median_successful_latency_seconds"]
    after = reports[3]["median_successful_latency_seconds"]
    reduction = round((before-after)/before*100, 2) if before and after is not None else None
    paired_deltas = [a["latency_seconds"]-b["latency_seconds"] for a, b in zip(baseline, candidate)
                     if "error" not in a and "error" not in b]
    regressions = []
    improvements = []
    for a, b in zip(baseline, candidate):
        key = "strict_match" if a["expected_source"] else "refusal_expanded_heuristic"
        if a.get(key) is True and b.get(key) is not True:
            regressions.append(a["id"])
        if a.get(key) is not True and b.get(key) is True:
            improvements.append(a["id"])
        if a.get("language_match") is True and b.get("language_match") is not True:
            regressions.append(a["id"] + ":language")
        if a.get("refusal_expanded_heuristic") is False and b.get("refusal_expanded_heuristic") is True and a["expected_source"]:
            regressions.append(a["id"] + ":false_abstention")
    # Decision is conservative: an experiment on synthetic cases, not a deployment guarantee.
    recommend = (reduction is not None and reduction >= 5 and not regressions
                 and not reports[5]["errors"] and not reports[3]["errors"]
                 and reports[3]["strict_match"]["rate"] is not None
                 and reports[3]["strict_match"]["rate"] >= max(0.9, reports[5]["strict_match"]["rate"])
                 and reports[3]["refusal_expanded_heuristic"]["rate"] is not None
                 and reports[3]["refusal_expanded_heuristic"]["rate"] >= max(0.8, reports[5]["refusal_expanded_heuristic"]["rate"]))
    return {"baseline_top_k_5": reports[5], "candidate_top_k_3": reports[3],
            "median_latency_reduction_percent": reduction,
            "median_paired_seconds_saved": round(statistics.median(paired_deltas), 3) if paired_deltas else None,
            "quality_regressions": regressions, "quality_improvements": improvements,
            "recommendation": "validate_top_k_3_on_more_cases" if recommend else "keep_top_k_5"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evaluation-performance-report.json"))
    parser.add_argument("--full", action="store_true", help="Compare all 50 original cases (100 measured calls).")
    args = parser.parse_args()
    documents, all_cases = build_dataset()
    cases = all_cases if args.full else [c for c in all_cases if c["id"] in INITIAL_IDS]
    with tempfile.TemporaryDirectory(prefix="atlas-perf-") as tmp:
        os.environ["DATA_DIR"] = tmp
        from fastapi.testclient import TestClient
        from app import main as atlas, config
        try:
            with TestClient(atlas.app) as client:
                groups = paired_compare(client, documents, cases)
        except RuntimeError as exc:
            parser.exit(1, f"{exc}\nNo comparison report created.\n")
        comparison = compare_results(groups)
        report = {"benchmark": "Atlas paired top-k performance experiment",
                  "mode": "local Ollama only; no cloud generation",
                  "embedding_model": config.EMBED_MODEL, "chat_model": config.CHAT_MODEL,
                  "warmup_calls_excluded": 2,
                  "measured_cases_per_setting": len(cases),
                  "comparison": comparison, "cases": groups,
                  "limitations": "Synthetic data, one observation per case and setting; answer and refusal heuristics are not semantic accuracy. Alternating order reduces warm/cache bias but does not eliminate it."}
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(comparison, ensure_ascii=False, indent=2))
    print(f"Report saved to {args.output}")
    return int(any("error" in row for rows in groups.values() for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())

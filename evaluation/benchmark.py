"""Run an offline-safe, rule-based evaluation through the actual Atlas API."""

import argparse
import json
import re
import statistics
import tempfile
import time
import unicodedata
from pathlib import Path

from evaluation.dataset import build_dataset
from app.diagnostics import diagnostics

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
REFUSALS = (
    "not enough information", "insufficient", "not specified", "not mentioned",
    "not provided", "not available", "not found", "does not mention", "do not mention",
    "no information", "cannot determine", "can't determine", "no evidence",
    "لا توجد", "لا يوجد", "غير مذكور", "غير محدد", "غير متوفر", "غير متاح",
    "لم يذكر", "لم تذكر", "لم يتم ذكر", "لم اجد", "لم يتم العثور", "لا يمكن تحديد",
    "لا استطيع تحديد", "لا تتوفر", "لا يوجد دليل", "غير كاف", "لا معلومات",
)


def normalize(text):
    text = unicodedata.normalize("NFKC", str(text)).casefold().translate(DIGITS)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = text.translate(str.maketrans("أإآ", "ااا")).replace("ـ", "")
    text = re.sub(r"(?<=\d)[,٬](?=\d{3}(?:\D|$))", "", text)
    return text


def contains_number(text, number):
    return bool(re.search(r"(?<![\d.])" + re.escape(number) + r"(?![\d.]\d|\d)", text))


def score_case(case, payload):
    """Heuristics: correct numeric value + unit, retrieved document, valid citation."""
    answer = str(payload.get("answer", ""))
    # Strip citation markers before matching numbers, so [12] cannot count as a value.
    refs = {int(v) for v in re.findall(r"\[(\d+)\]", normalize(answer))}
    clean = normalize(re.sub(r"\[[٠-٩۰-۹0-9]+\]", "", answer))
    sources = payload.get("sources") or []
    observed = diagnostics(case.get("question", answer), answer, sources)
    findings = {"language_match": observed["language_match"],
                "refusal_expanded_heuristic": observed["possible_refusal"],
                "warnings": observed["warnings"]}
    if case["source"] is None:
        return {"refusal_detected": any(normalize(phrase) in clean for phrase in REFUSALS), **findings}
    expected = case["source"]
    target_refs = {s["number"] for s in sources if s.get("name") == expected}
    valid_refs = {s["number"] for s in sources}
    comparable = {"value_match": contains_number(clean, case["number"])
                  and any(normalize(unit) in clean for unit in case["units"]),
                  "retrieval_hit_at_1": bool(sources and sources[0].get("name") == expected),
                  "retrieval_hit_at_5": bool(target_refs),
                  "citation_match": bool(refs & target_refs) and refs <= valid_refs}
    comparable["strict_match"] = all(comparable[k] for k in
                                    ("value_match", "retrieval_hit_at_5", "citation_match"))
    return {**comparable, **findings}


def index_documents(client, documents):
    """Upload the synthetic corpus; ask via /api/ask, never an existing user database."""
    doc_ids = []
    for filename, content in documents.items():
        response = client.post("/api/documents",
                               files={"file": (filename, content.encode("utf-8"), "text/plain")})
        if response.status_code != 201:
            raise RuntimeError(f"Indexing {filename} failed (HTTP {response.status_code}): {response.text[:300]}")
        doc_ids.append(response.json()["id"])

    return doc_ids


def ask_case(client, case, doc_ids, top_k=5):
    started = time.perf_counter()
    row = {"id": case["id"], "language": case["language"], "question": case["question"],
           "expected_source": case["source"], "expected_number": case.get("number")}
    try:
        response = client.post("/api/ask", json={"question": case["question"],
                                                "provider": "ollama", "allow_cloud": False,
                                                "document_ids": doc_ids, "top_k": top_k})
        if response.status_code != 200:
            row["error"] = f"HTTP {response.status_code}: {response.text[:300]}"
        else:
            payload = response.json()
            row.update({"answer": payload.get("answer"), "provider": payload.get("provider"),
                        "sources": payload.get("sources", []),
                        "performance": payload.get("performance", {}), "top_k": top_k})
            row.update(score_case(case, payload))
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    row["latency_seconds"] = round(time.perf_counter() - started, 3)
    return row


def run_cases(client, documents, cases):
    doc_ids = index_documents(client, documents)
    return [ask_case(client, case, doc_ids) for case in cases]


def summarize(rows):
    positive = [row for row in rows if row["expected_source"] is not None]
    negative = [row for row in rows if row["expected_source"] is None]

    def metric(group, key):
        total = len(group)
        passed = sum(row.get(key) is True for row in group)
        return {"passed": passed, "total": total,
                "rate": round(passed / total, 4) if total else None}

    def language_summary(lang):
        pos = [r for r in positive if r["language"] == lang]
        neg = [r for r in negative if r["language"] == lang]
        return {"strict_match": metric(pos, "strict_match"),
                "refusal_detected": metric(neg, "refusal_detected"),
                "language_match": metric(pos + neg, "language_match")}

    times = [r["latency_seconds"] for r in rows if "error" not in r]
    return {"total": len(rows), "successful_requests": len(times),
            "errors": sum("error" in r for r in rows),
            **{k: metric(positive, k) for k in ("value_match", "retrieval_hit_at_1",
                                                "retrieval_hit_at_5", "citation_match", "strict_match")},
            "refusal_detected": metric(negative, "refusal_detected"),
            "refusal_expanded_heuristic": metric(negative, "refusal_expanded_heuristic"),
            "possible_false_abstention": metric(positive, "refusal_expanded_heuristic"),
            "language_match": metric(rows, "language_match"),
            "warnings": {warning: sum(warning in row.get("warnings", []) for row in rows)
                         for warning in ("missing_citation", "unknown_citation", "language_mismatch")},
            "median_successful_latency_seconds": round(statistics.median(times), 3) if times else None,
            "by_language": {lang: language_summary(lang) for lang in ("ar", "en")}}


def replay_report(report, cases):
    """Rescore previously recorded responses without a model call."""
    by_id = {case["id"]: case for case in cases}
    rows = []
    for row in report["cases"]:
        case = by_id[row["id"]]
        if (case["question"] != row["question"] or case["source"] != row["expected_source"]
                or case.get("number") != row.get("expected_number")):
            raise ValueError(f"Dataset mismatch: {row['id']}")
        copy = dict(row)
        if "error" not in row:
            copy.update(score_case(case, row))
        rows.append(copy)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evaluation-report.json"))
    parser.add_argument("--limit", type=int, help="Run only the first N questions for a smoke test.")
    parser.add_argument("--cases", nargs="+", help="Run specific case IDs instead of all cases.")
    parser.add_argument("--replay", type=Path, help="Rescore an existing report without Ollama.")
    args = parser.parse_args()
    documents, cases = build_dataset()
    if sum((args.limit is not None, bool(args.cases), bool(args.replay))) > 1:
        parser.error("Choose only one of --limit, --cases or --replay.")
    if args.replay:
        if args.replay.resolve() == args.output.resolve():
            parser.error("Choose a different output path so the original report is preserved.")
        saved = json.loads(args.replay.read_text(encoding="utf-8-sig"))
        rows = replay_report(saved, cases)
        report = {**saved, "benchmark": "Atlas v3 offline replay (no new model calls)",
                  "replayed_from": args.replay.name, "summary": summarize(rows), "cases": rows}
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
        print(f"Rescored saved responses; report saved to {args.output}")
        return 0
    if args.cases:
        selected = set(args.cases)
        known = {case["id"] for case in cases}
        if selected - known:
            parser.error("Unknown IDs: " + ", ".join(sorted(selected - known)))
        cases = [case for case in cases if case["id"] in selected]
    if args.limit is not None:
        if not 1 <= args.limit <= len(cases):
            parser.error(f"--limit must be from 1 to {len(cases)}")
        cases = cases[:args.limit]
    # Set the data location before importing app.main, which creates its store at import.
    import os
    with tempfile.TemporaryDirectory(prefix="atlas-eval-") as tmp:
        os.environ["DATA_DIR"] = tmp
        from fastapi.testclient import TestClient
        from app import main as atlas, config
        with TestClient(atlas.app) as client:
            try:
                rows = run_cases(client, documents, cases)
            except RuntimeError as exc:
                parser.exit(1, f"{exc}\nNo benchmark report was created. Check your local Ollama models.\n")
        summary = summarize(rows)
        report = {"benchmark": "Atlas synthetic bilingual evaluation v3",
                  "mode": "local Ollama only; no cloud generation",
                  "embedding_model": config.EMBED_MODEL, "chat_model": config.CHAT_MODEL,
                  "summary": summary, "cases": rows,
                  "limitations": "Rule-based value, citation, retrieval, refusal and script heuristics; not semantic accuracy. Original v1 refusal metric retained. Errors count as failures."}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Report saved to {args.output}")
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

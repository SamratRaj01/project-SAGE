"""Retrieval comparison: vector search + rerank (A/B) vs Claude-as-retriever (C/D).

Usage (run from the project root, with .venv active):
    .venv\\Scripts\\python exp-retrieval-comparison\\run_experiment.py run
    .venv\\Scripts\\python exp-retrieval-comparison\\run_experiment.py prep-d --out <path>
    .venv\\Scripts\\python exp-retrieval-comparison\\run_experiment.py score
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Any

import numpy as np

EXP_DIR = Path(__file__).resolve().parent
XLSX_PATH = EXP_DIR / "Fact Checker MVP Test Set.xlsx"
SOURCE = "SNHU_STARS_2026"
NO_SOURCE_IDS = {f"Q{i:02d}" for i in range(23, 31)}
PARTIAL_SOURCE_IDS = {"Q43", "Q44"}  # expected_verdict "source not found" but DO have a chunk_id
K = 5


def load_test_set() -> list[dict[str, Any]]:
    import openpyxl

    wb = openpyxl.load_workbook(XLSX_PATH, read_only=True, data_only=True)
    ws = wb["Test Set"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    out = []
    for r in rows[1:]:
        d = dict(zip(header, r, strict=True))
        if d.get("id"):
            out.append(d)
    return out


def gold_ids(cell: str | None) -> list[str]:
    return [c.strip() for c in cell.split("|")] if cell else []


def write_claims_only(rows: list[dict[str, Any]], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "claim"])
        for r in rows:
            w.writerow([r["id"], r["claim"]])


def run_arm(retriever: Any, rows: list[dict[str, Any]], k: int = K) -> dict[str, Any]:
    out = {}
    for r in rows:
        start = time.perf_counter()
        hits = retriever.search(r["claim"], k=k, source=SOURCE)
        latency = time.perf_counter() - start
        out[r["id"]] = {
            "latency_s": latency,
            "hits": [
                {"chunk_id": h.id, "score": h.score, "rerank_score": h.rerank_score} for h in hits
            ],
        }
    return out


def cmd_run() -> None:
    from sustaincheck.config import get_settings, without_reranking
    from sustaincheck.factory import build_retriever

    rows = load_test_set()
    write_claims_only(rows, EXP_DIR / "claims_only.csv")

    settings = get_settings()
    vector_retriever = build_retriever(without_reranking(settings))
    a_results = run_arm(vector_retriever, rows)
    (EXP_DIR / "a_results.json").write_text(json.dumps(a_results, indent=2), encoding="utf-8")

    rerank_retriever = build_retriever(settings)
    b_results = run_arm(rerank_retriever, rows)
    (EXP_DIR / "b_results.json").write_text(json.dumps(b_results, indent=2), encoding="utf-8")

    print(f"Wrote claims_only.csv, a_results.json, b_results.json for {len(rows)} claims.")


def cmd_prep_d(out_path: Path) -> None:
    """Write {claim_id: [chunk_text, ...]} for arm B's top-5, text only (no ids, no scores)."""
    from sustaincheck.config import get_settings
    from sustaincheck.factory import build_store

    b_results = json.loads((EXP_DIR / "b_results.json").read_text(encoding="utf-8"))
    store = build_store(get_settings())
    records = store.get_records(SOURCE)
    out = {
        claim_id: [records[h["chunk_id"]][0] for h in data["hits"]]
        for claim_id, data in b_results.items()
    }
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")


def normalize(text: str) -> str:
    # strip docling's "- " line-start list markers: the same table value renders as
    # "field:\n- 40.0" in the stored chunk but "field:\n40.0" in the raw text dump arm C read
    text = re.sub(r"(^|\n)-\s+", r"\1", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def match_quote(quote: str, chunk_texts: dict[str, str]) -> list[str]:
    """Chunk ids whose text contains the quote, whitespace/case-normalized."""
    q = normalize(quote)
    if not q:
        return []
    return [cid for cid, text in chunk_texts.items() if q in normalize(text)]


def first_gold_rank(ranked_ids: list[str], gold: set[str]) -> int | None:
    return next((i + 1 for i, cid in enumerate(ranked_ids) if cid in gold), None)


def precision_at_k(ranked_ids: list[str], gold: set[str]) -> float:
    return len([cid for cid in ranked_ids if cid in gold]) / len(ranked_ids) if ranked_ids else 0.0


def bootstrap_ci(values: list[float], n_boot: int = 2000, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    arr = np.asarray(values)
    means = [rng.choice(arr, size=len(arr), replace=True).mean() for _ in range(n_boot)]
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def ab_claim_metrics(results: dict[str, Any], claim_id: str, gold: set[str]) -> dict[str, Any]:
    ranked = [h["chunk_id"] for h in results[claim_id]["hits"]]
    rank = first_gold_rank(ranked, gold)
    return {
        "ranked_ids": ranked,
        "rank": rank,
        "hit1": rank is not None and rank <= 1,
        "hit3": rank is not None and rank <= 3,
        "hit5": rank is not None and rank <= 5,
        "recip": 1 / rank if rank else 0.0,
        "full_recall5": gold.issubset(set(ranked)),
        "precision5": precision_at_k(ranked, gold),
        "top1_score": results[claim_id]["hits"][0]["score"] if results[claim_id]["hits"] else None,
    }


def cd_claim_metrics(
    answers: dict[str, Any], claim_id: str, gold: set[str], chunk_texts: dict[str, str]
) -> dict[str, Any]:
    ans = answers.get(claim_id, {"quotes": [], "none": True})
    quotes = ans.get("quotes") or []
    matched = [match_quote(q, chunk_texts) for q in quotes]
    is_fabricated = [len(m) == 0 for m in matched]
    is_wrong = [len(m) > 0 and not (set(m) & gold) for m in matched]
    hit_rank = next((i + 1 for i, m in enumerate(matched) if set(m) & gold), None)
    matched_ids: set[str] = set().union(*matched) if matched else set()
    return {
        "none": bool(ans.get("none")),
        "num_quotes": len(quotes),
        "matched_ids": sorted(matched_ids),
        "fabricated": is_fabricated,
        "wrong_evidence": is_wrong,
        "rank": hit_rank,
        "hit1": hit_rank == 1,
        "hit3": hit_rank is not None and hit_rank <= 3,
        "recip": 1 / hit_rank if hit_rank else 0.0,
        "full_recall": gold.issubset(matched_ids & gold),
    }


def threshold_table(
    gold_scores: list[float], none_scores: list[float], thresholds: list[float]
) -> list[dict[str, Any]]:
    rows = []
    for t in thresholds:
        misses = sum(s < t for s in gold_scores)
        false_pos = sum(s >= t for s in none_scores)
        n = len(gold_scores) + len(none_scores)
        acc = (len(gold_scores) - misses + len(none_scores) - false_pos) / n if n else 0.0
        rows.append(
            {
                "threshold": t,
                "miss_rate": misses / len(gold_scores) if gold_scores else 0.0,
                "false_positive_rate": false_pos / len(none_scores) if none_scores else 0.0,
                "accuracy": acc,
            }
        )
    return rows


def summarize(items: list[dict[str, Any]], multi_items: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(items)
    hit3_vals = [float(m["hit3"]) for m in items]
    mrr_vals = [m["recip"] for m in items]
    recall_key = "full_recall5" if items and "full_recall5" in items[0] else "full_recall"
    return {
        "hit1": sum(m["hit1"] for m in items) / n,
        "hit3": sum(hit3_vals) / n,
        "hit5": sum(m.get("hit5", m["hit3"]) for m in items) / n,
        "mrr": sum(mrr_vals) / n,
        "full_recall_multi": sum(m[recall_key] for m in multi_items) / len(multi_items)
        if multi_items
        else None,
        "n_multi": len(multi_items),
        "hit3_ci": bootstrap_ci(hit3_vals),
        "mrr_ci": bootstrap_ci(mrr_vals),
    }


def cmd_score() -> None:
    from sustaincheck.config import get_settings
    from sustaincheck.factory import build_store

    rows = load_test_set()
    a_results = json.loads((EXP_DIR / "a_results.json").read_text(encoding="utf-8"))
    b_results = json.loads((EXP_DIR / "b_results.json").read_text(encoding="utf-8"))
    c_answers = json.loads((EXP_DIR / "c_answers.json").read_text(encoding="utf-8"))
    d_answers = json.loads((EXP_DIR / "d_answers.json").read_text(encoding="utf-8"))

    store = build_store(get_settings())
    chunk_texts = {cid: text for cid, (text, _meta) in store.get_records(SOURCE).items()}

    gold_rows = [r for r in rows if gold_ids(r["chunk_id"])]
    none_rows = [r for r in rows if not gold_ids(r["chunk_id"])]
    assert {r["id"] for r in none_rows} == NO_SOURCE_IDS
    golds = {r["id"]: set(gold_ids(r["chunk_id"])) for r in gold_rows}
    multi_ids = {cid for cid, g in golds.items() if len(g) > 1}

    # per-claim metrics for every arm, computed once and reused below
    metrics: dict[str, dict[str, dict[str, Any]]] = {
        "A": {cid: ab_claim_metrics(a_results, cid, golds[cid]) for cid in golds},
        "B": {cid: ab_claim_metrics(b_results, cid, golds[cid]) for cid in golds},
        "C": {cid: cd_claim_metrics(c_answers, cid, golds[cid], chunk_texts) for cid in golds},
        "D": {cid: cd_claim_metrics(d_answers, cid, golds[cid], chunk_texts) for cid in golds},
    }

    per_claim = [
        {
            "claim_id": r["id"],
            "arm": arm,
            "claim": r["claim"],
            "expected_verdict": r["expected_verdict"],
            "claim_difficulty": r["claim_difficulty"],
            "gold_ids": " | ".join(sorted(golds[r["id"]])),
            "returned_or_matched_ids": " | ".join(
                metrics[arm][r["id"]]["ranked_ids" if arm in ("A", "B") else "matched_ids"]
            ),
            "hit3": metrics[arm][r["id"]]["hit3"],
            "rank": metrics[arm][r["id"]]["rank"],
        }
        for r in gold_rows
        for arm in ("A", "B", "C", "D")
    ]
    with (EXP_DIR / "per_claim_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(per_claim[0].keys()))
        w.writeheader()
        w.writerows(per_claim)

    summary = {
        arm: summarize(list(metrics[arm].values()), [metrics[arm][cid] for cid in multi_ids])
        for arm in ("A", "B", "C", "D")
    }
    summary["A"]["precision5"] = sum(m["precision5"] for m in metrics["A"].values()) / len(golds)
    summary["B"]["precision5"] = sum(m["precision5"] for m in metrics["B"].values()) / len(golds)
    summary["A"]["mean_latency_s"] = sum(v["latency_s"] for v in a_results.values()) / len(rows)
    summary["B"]["mean_latency_s"] = sum(v["latency_s"] for v in b_results.values()) / len(rows)

    for arm in ("C", "D"):
        arm_metrics = list(metrics[arm].values())
        fabricated = [f for m in arm_metrics for f in m["fabricated"]]
        wrong = [w for m in arm_metrics for w in m["wrong_evidence"]]
        summary[arm]["fabricated_rate"] = sum(fabricated) / len(fabricated) if fabricated else 0.0
        summary[arm]["wrong_evidence_rate"] = sum(wrong) / len(wrong) if wrong else 0.0
        summary[arm]["wrongful_none_rate"] = sum(m["none"] for m in arm_metrics) / len(golds)

    no_source_report = {}
    no_source_passes = (("Q23-30 only", []), ("Q23-30 + Q43/Q44", list(PARTIAL_SOURCE_IDS)))
    for label, extra_negatives in no_source_passes:
        negative_rows = none_rows + [r for r in gold_rows if r["id"] in extra_negatives]
        positive_rows = [r for r in gold_rows if r["id"] not in extra_negatives]
        report: dict[str, Any] = {}
        for arm, results in (("A", a_results), ("B", b_results)):
            gold_scores = [results[r["id"]]["hits"][0]["score"] for r in positive_rows]
            none_scores = [results[r["id"]]["hits"][0]["score"] for r in negative_rows]
            thresholds = [round(t, 2) for t in np.arange(0.3, 0.95, 0.05)]
            report[arm] = {
                "mean_gold_top1": sum(gold_scores) / len(gold_scores),
                "mean_none_top1": sum(none_scores) / len(none_scores),
                "thresholds": threshold_table(gold_scores, none_scores, thresholds),
            }
        for arm, answers in (("C", c_answers), ("D", d_answers)):
            abstained = sum(answers.get(r["id"], {}).get("none", False) for r in negative_rows)
            report[arm] = {"abstention_accuracy": abstained / len(negative_rows)}
        no_source_report[label] = report

    disagreements = [
        {
            "claim_id": r["id"],
            "claim": r["claim"],
            "gold_ids": r["chunk_id"],
            **{arm: metrics[arm][r["id"]]["hit3"] for arm in ("A", "B", "C", "D")},
        }
        for r in gold_rows
        if len({metrics[arm][r["id"]]["hit3"] for arm in ("A", "B", "C", "D")}) > 1
    ]

    breakdown: dict[str, dict[str, dict[str, float]]]
    breakdown = {"expected_verdict": {}, "claim_difficulty": {}}
    for key in breakdown:
        for value in sorted({r[key] for r in gold_rows}):
            group_ids = [r["id"] for r in gold_rows if r[key] == value]
            breakdown[key][value] = {
                arm: sum(metrics[arm][cid]["hit3"] for cid in group_ids) / len(group_ids)
                for arm in ("A", "B", "C", "D")
            }

    out = {
        "n_gold_claims": len(golds),
        "n_no_source_claims": len(none_rows),
        "summary": summary,
        "no_source_report": no_source_report,
        "disagreements": disagreements,
        "breakdown": breakdown,
    }
    (EXP_DIR / "metrics.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(json.dumps(out, indent=2, default=str))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run")
    prep_d = sub.add_parser("prep-d")
    prep_d.add_argument("--out", type=Path, required=True)
    sub.add_parser("score")
    args = parser.parse_args()

    if args.cmd == "run":
        cmd_run()
    elif args.cmd == "prep-d":
        cmd_prep_d(args.out)
    elif args.cmd == "score":
        cmd_score()


if __name__ == "__main__":
    main()

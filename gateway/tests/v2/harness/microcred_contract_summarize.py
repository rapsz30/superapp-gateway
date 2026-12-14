"""Ringkasan uji kontrak microcred dari data mentah (trial-*.json): CSV agregat + summary.json."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness.results_io import read_trials, write_csv  # noqa: E402
from harness.stats import quantile_ci, wilson  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "microcred-contract"
COLUMNS = [
    "sequence", "pattern_id", "started_at", "assessment_id", "final_status",
    "submit_to_completed_sec", "server_processing_duration_ms", "n_recommendations", "recs_5_to_10",
    "degraded", "essay_scoring_failed_or_fallback", "essay_failed_and_not_degraded",
    "heading_theory", "heading_essay", "heading_profile", "heading_readiness", "all_4_headings_present",
    "error_message", "commit_hash", "recorded_at", "llm_model", "images_summary",
]


def _prop(k: int, n: int) -> dict:
    w = wilson(k, n)
    return {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in w.items()}


def _lat(values: list[float]) -> dict:
    out = {}
    for name, q in (("p50", 0.5), ("p95", 0.95)):
        ci = quantile_ci(values, q)
        out[name] = {
            k: (round(v, 4 if k == "coverage" else 2) if isinstance(v, float) else v)
            for k, v in ci.items()
        }
    return out


def main() -> dict:
    trials = read_trials(OUT_DIR)
    if not trials:
        print("Tidak ada trial-*.json")
        return {}
    trials = sorted(trials, key=lambda x: x["cycle"]["sequence"])

    rows = []
    for t in trials:
        m, cy, ev = t["metadata"], t["cycle"], t["evaluation"]
        hd = ev["summary_headings"]
        imgs = "; ".join(f"{k}={v['image']}({v['image_id'][:19]})" for k, v in sorted(m["image_versions"].items()))
        rows.append({
            "sequence": cy["sequence"], "pattern_id": cy["pattern_id"], "started_at": cy["started_at"],
            "assessment_id": cy["assessment_id"] or "", "final_status": ev["final_status"],
            "submit_to_completed_sec": ev["submit_to_completed_sec"],
            "server_processing_duration_ms": ev["server_processing_duration_ms"],
            "n_recommendations": ev["n_recommendations"], "recs_5_to_10": ev["recs_5_to_10"],
            "degraded": ev["degraded"],
            "essay_scoring_failed_or_fallback": ev["essay_scoring_failed_or_fallback"],
            "essay_failed_and_not_degraded": ev["essay_failed_and_not_degraded"],
            "heading_theory": hd["theory"], "heading_essay": hd["essay"],
            "heading_profile": hd["profile"], "heading_readiness": hd["readiness"],
            "all_4_headings_present": hd["all_4_headings_present"],
            "error_message": ev["error_message"] or "",
            "commit_hash": m["commit_hash"], "recorded_at": m["recorded_at"],
            "llm_model": "; ".join(f"{k}={v}" for k, v in m["llm_model"].items()), "images_summary": imgs,
        })
    write_csv(OUT_DIR / "trials.csv", rows, COLUMNS)

    n = len(trials)
    evs = [t["evaluation"] for t in trials]
    completed = [t for t in trials if t["evaluation"]["final_status"] == "completed"]
    nc = len(completed)

    times_sec = [t["evaluation"]["submit_to_completed_sec"] for t in completed if t["evaluation"]["submit_to_completed_sec"] is not None]
    srv_ms = [float(t["evaluation"]["server_processing_duration_ms"]) for t in completed if t["evaluation"]["server_processing_duration_ms"] is not None]

    fallback_not_degraded = [
        {
            "sequence": t["cycle"]["sequence"],
            "pattern_id": t["cycle"]["pattern_id"],
            "assessment_id": t["cycle"]["assessment_id"],
            "degraded": t["evaluation"]["degraded"],
            "log_markers": t["evaluation"]["essay_diagnostics"]["log_markers"],
            "score_breakdown_fallback": t["evaluation"]["essay_diagnostics"]["score_breakdown_fallback"],
            "failed_jobs": t["evaluation"]["essay_diagnostics"]["failed_jobs"],
        }
        for t in trials if t["evaluation"]["essay_failed_and_not_degraded"]
    ]

    by_pat = defaultdict(list)
    for t in trials:
        by_pat[t["cycle"]["pattern_id"]].append(t)
    pat_summary = {}
    for pid, items in by_pat.items():
        pevs = [x["evaluation"] for x in items]
        ptimes = [e["submit_to_completed_sec"] for e in pevs if e["final_status"] == "completed" and e["submit_to_completed_sec"] is not None]
        pat_summary[pid] = {
            "n": len(items),
            "completed": _prop(sum(1 for e in pevs if e["final_status"] == "completed"), len(items)),
            "recs_5_to_10": _prop(sum(1 for e in pevs if e["recs_5_to_10"]), len(items)),
            "degraded": _prop(sum(1 for e in pevs if e["degraded"]), len(items)),
            "essay_scoring_failed_or_fallback": _prop(sum(1 for e in pevs if e["essay_scoring_failed_or_fallback"]), len(items)),
            "essay_failed_and_not_degraded": _prop(sum(1 for e in pevs if e["essay_failed_and_not_degraded"]), len(items)),
            "all_4_headings_present": _prop(sum(1 for e in pevs if e["summary_headings"]["all_4_headings_present"]), len(items)),
            "completion_time_sec": _lat(ptimes),
        }

    run_meta = {}
    mp = OUT_DIR / "run-meta.json"
    if mp.exists():
        run_meta = json.loads(mp.read_text(encoding="utf-8"))

    summary = {
        "metadata": {**trials[0]["metadata"], "scope": "microcred-contract-summary"},
        "planned_cycles": run_meta.get("planned_cycles"),
        "executed_cycles": n,
        "aborted": run_meta.get("aborted"),
        "abort_reason": run_meta.get("abort_reason"),
        "worker_observation": run_meta.get("worker_observation"),
        "completion_rate": _prop(nc, n),
        "recs_5_to_10_of_all": _prop(sum(1 for e in evs if e["recs_5_to_10"]), n),
        "recs_5_to_10_of_completed": _prop(sum(1 for t in completed if t["evaluation"]["recs_5_to_10"]), nc),
        "degraded_rate": _prop(sum(1 for e in evs if e["degraded"]), n),
        "essay_scoring_failed_or_fallback_rate": _prop(sum(1 for e in evs if e["essay_scoring_failed_or_fallback"]), n),
        "essay_failed_and_not_degraded_rate": _prop(len(fallback_not_degraded), n),
        "essay_failed_and_not_degraded_cycles": fallback_not_degraded,
        "summary_4_headings_of_all": _prop(sum(1 for e in evs if e["summary_headings"]["all_4_headings_present"]), n),
        "summary_4_headings_of_completed": _prop(sum(1 for t in completed if t["evaluation"]["summary_headings"]["all_4_headings_present"]), nc),
        "completion_time_sec_completed": {"n": len(times_sec), **_lat(times_sec)},
        "server_processing_duration_ms_completed": {"n": len(srv_ms), **_lat(srv_ms)},
        "by_pattern": pat_summary,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ringkasan: {n} siklus -> trials.csv, summary.json")
    return summary


if __name__ == "__main__":
    main()

"""Ringkasan uji kontrak judul dari data mentah (trial-*.json): CSV agregat + summary.json.

Definisi (semua penyebut = percobaan yang dijalankan, kecuali dinyatakan lain):
- success      : HTTP 200 dan respons valid terhadap skema.
- exactly_3    : HTTP 200 dan jumlah judul tepat 3 (percobaan gagal dihitung bukan-3).
- 5xx          : status HTTP 500..599.
- latensi p50/p95: dari percobaan yang menerima respons HTTP (status > 0), CI bebas distribusi
  (statistik terurut); juga dilaporkan khusus HTTP 200.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness.results_io import read_trials, write_csv  # noqa: E402
from harness.stats import quantile_ci, wilson  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "judul-contract"
COLUMNS = ["sequence", "profile_id", "repeat", "started_at", "http_status", "latency_ms", "schema_valid",
           "n_titles", "exactly_3_titles", "has_references", "n_references", "n_fallback_references",
           "is_5xx", "error_message", "commit_hash", "recorded_at", "llm_model", "images_summary"]


def _rows(trials: list[dict]) -> list[dict]:
    rows = []
    for t in sorted(trials, key=lambda x: x["trial"]["sequence"]):
        m, tr, rs, ev = t["metadata"], t["trial"], t["response"], t["evaluation"]
        imgs = "; ".join(f"{k}={v['image']}({v['image_id'][:19]})" for k, v in sorted(m["image_versions"].items()))
        rows.append({
            "sequence": tr["sequence"], "profile_id": tr["profile_id"], "repeat": tr["repeat"],
            "started_at": tr["started_at"], "http_status": rs["http_status"], "latency_ms": rs["latency_ms"],
            "schema_valid": ev["schema_valid"], "n_titles": ev["n_titles"], "exactly_3_titles": ev["exactly_3_titles"],
            "has_references": ev["has_references"], "n_references": ev["n_references"],
            "n_fallback_references": ev["n_fallback_references"], "is_5xx": ev["is_5xx"],
            "error_message": ev["error_message"] or "", "commit_hash": m["commit_hash"],
            "recorded_at": m["recorded_at"],
            "llm_model": "; ".join(f"{k}={v}" for k, v in m["llm_model"].items()), "images_summary": imgs,
        })
    return rows


def _prop(k: int, n: int) -> dict:
    w = wilson(k, n)
    return {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in w.items()}


def _lat(values: list[float]) -> dict:
    out = {}
    for name, q in (("p50", 0.5), ("p95", 0.95)):
        ci = quantile_ci(values, q)
        out[name] = {
            k: (round(v, 4 if k == "coverage" else 1) if isinstance(v, float) else v)
            for k, v in ci.items()
        }
    return out


def main() -> dict:
    trials = read_trials(OUT_DIR)
    if not trials:
        print("Tidak ada trial-*.json")
        return {}
    rows = _rows(trials)
    write_csv(OUT_DIR / "trials.csv", rows, COLUMNS)

    n = len(trials)
    ev = [t["evaluation"] for t in trials]
    rs = [t["response"] for t in trials]
    success = sum(1 for e in ev if e["schema_valid"])
    exact3 = sum(1 for e in ev if e["exactly_3_titles"])
    ok200 = [(e, r) for e, r in zip(ev, rs) if r["http_status"] == 200]
    exact3_given_200 = sum(1 for e, _ in ok200 if e["exactly_3_titles"])
    five_xx = sum(1 for e in ev if e["is_5xx"])
    with_ref = sum(1 for e, _ in ok200 if e["has_references"])
    all_fallback = sum(1 for e, _ in ok200 if e["n_references"] > 0 and e["n_fallback_references"] == e["n_references"])
    lat_http = [r["latency_ms"] for r in rs if r["http_status"] > 0]
    lat_200 = [r["latency_ms"] for r in rs if r["http_status"] == 200]
    status_counts: dict[str, int] = {}
    for r in rs:
        status_counts[str(r["http_status"])] = status_counts.get(str(r["http_status"]), 0) + 1
    errors: dict[str, int] = {}
    for e in ev:
        if e["error_message"]:
            errors[e["error_message"][:200]] = errors.get(e["error_message"][:200], 0) + 1

    run_meta = {}
    mp = OUT_DIR / "run-meta.json"
    if mp.exists():
        run_meta = json.loads(mp.read_text(encoding="utf-8"))

    summary = {
        "metadata": {**trials[0]["metadata"], "scope": "judul-contract-summary"},
        "planned_trials": run_meta.get("planned_trials"),
        "executed_trials": n,
        "aborted": run_meta.get("aborted"),
        "abort_reason": run_meta.get("abort_reason"),
        "http_status_counts": status_counts,
        "success_rate": _prop(success, n),
        "exactly_3_titles_of_all": _prop(exact3, n),
        "exactly_3_titles_of_http200": _prop(exact3_given_200, len(ok200)),
        "http_5xx_rate": _prop(five_xx, n),
        "http200_with_references": _prop(with_ref, len(ok200)),
        "http200_all_references_fallback": _prop(all_fallback, len(ok200)),
        "latency_ms_all_http_responses": {"n": len(lat_http), **_lat(lat_http)},
        "latency_ms_http200_only": {"n": len(lat_200), **_lat(lat_200)},
        "error_messages": errors,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ringkasan: {n} percobaan -> trials.csv, summary.json")
    return summary


if __name__ == "__main__":
    main()

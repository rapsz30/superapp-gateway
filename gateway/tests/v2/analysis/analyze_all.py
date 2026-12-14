"""Analisis terpadu berbasis data mentah seluruh pengujian di gateway/tests/v2/.

Hanya membaca berkas mentah per percobaan / per run / per skenario (bukan ringkasan markdown
atau summary.json), lalu menghitung:
- Proporsi + interval kepercayaan Wilson 95%
- Latensi: median (p50), Q1, Q3, IQR (Q3 - Q1), dan p95
- Jumlah percobaan, jumlah gagal beserta kategori penyebabnya
- Daftar percobaan ganjil (outlier) tanpa membuangnya

Keluaran:
- gateway/tests/v2/analysis/proportions.csv
- gateway/tests/v2/analysis/latency_stats.csv
- gateway/tests/v2/analysis/outliers.csv
- gateway/tests/v2/analysis/failures.csv
- gateway/tests/v2/analysis/analysis-summary.json
"""
from __future__ import annotations

import csv
import glob
import json
import math
import sys
from collections import Counter
from pathlib import Path

V2_DIR = Path(__file__).resolve().parents[1]
HARNESS_DIR = V2_DIR / "harness"
OUT_DIR = Path(__file__).resolve().parent
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from meta import now_iso  # noqa: E402
from stats import quantile, wilson  # noqa: E402


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def latency_summary(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "median": None, "q1": None, "q3": None, "iqr": None, "p95": None, "min": None, "max": None}
    q1 = quantile(values, 0.25)
    med = quantile(values, 0.50)
    q3 = quantile(values, 0.75)
    p95 = quantile(values, 0.95)
    iqr = (q3 - q1) if (q1 is not None and q3 is not None) else None
    return {
        "n": len(values),
        "median": round(med, 3) if med is not None else None,
        "q1": round(q1, 3) if q1 is not None else None,
        "q3": round(q3, 3) if q3 is not None else None,
        "iqr": round(iqr, 3) if iqr is not None else None,
        "p95": round(p95, 3) if p95 is not None else None,
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


def tukey_outliers(items: list[tuple[str, float]], direction: str = "both") -> list[dict]:
    """Deteksi outlier dengan pagar Tukey Q1 - 1.5*IQR dan Q3 + 1.5*IQR tanpa membuang data."""
    if len(items) < 4:
        return []
    vals = [v for _, v in items]
    q1 = quantile(vals, 0.25)
    q3 = quantile(vals, 0.75)
    assert q1 is not None and q3 is not None
    iqr = q3 - q1
    lo_fence = q1 - 1.5 * iqr
    hi_fence = q3 + 1.5 * iqr
    found = []
    for label, v in items:
        if (direction in ("both", "high") and v > hi_fence) or (direction in ("both", "low") and v < lo_fence):
            found.append({
                "label": label,
                "value": round(v, 3),
                "q1": round(q1, 3),
                "q3": round(q3, 3),
                "iqr": round(iqr, 3),
                "lo_fence": round(lo_fence, 3),
                "hi_fence": round(hi_fence, 3),
            })
    return found


def add_prop(rows: list[dict], suite: str, metric: str, k: int, n: int) -> None:
    w = wilson(k, n)
    rows.append({
        "suite": suite,
        "metric": metric,
        "k": k,
        "n": n,
        "proportion": round(w["p"], 4) if w["p"] is not None else None,
        "wilson_lo_95": round(w["lo"], 4) if w["lo"] is not None else None,
        "wilson_hi_95": round(w["hi"], 4) if w["hi"] is not None else None,
    })


def analyze_smoke_s1(props: list[dict], lats: list[dict], fails: list[dict], outliers: list[dict]) -> dict:
    raw_smoke = _read_json(V2_DIR / "smoke-s1" / "smoke-test-raw.json")
    checks = raw_smoke.get("checks") or []
    passed = sum(1 for c in checks if c.get("passed"))
    add_prop(props, "smoke-s1 (smoke)", "checks_passed", passed, len(checks))
    for c in checks:
        if not c.get("passed"):
            fails.append({"suite": "smoke-s1 (smoke)", "trial_id": str(c.get("index")), "cause": f"smoke_fail: {c.get('name')}"})

    for cond, pat in (("s1a-healthz", "s1a-healthz-100rps-r*.json"),
                      ("s1b-gw-tracks", "s1b-gw-tracks-100rps-r*.json"),
                      ("s1c-direct-tracks", "s1c-direct-tracks-100rps-r*.json")):
        files = sorted((V2_DIR / "smoke-s1").glob(pat))
        p50s, p95s = [], []
        total_reqs = 0
        total_fails = 0
        for fp in files:
            m = _read_json(fp).get("metrics") or {}
            dur = m.get("http_req_duration{phase:main}") or m.get("http_req_duration{expected_response:true}") or m.get("http_req_duration") or {}
            p50 = dur.get("p(50)")
            p95 = dur.get("p(95)")
            if isinstance(p50, (int, float)):
                p50s.append((fp.stem, float(p50)))
            if isinstance(p95, (int, float)):
                p95s.append((fp.stem, float(p95)))
            reqs = int((m.get("http_reqs") or {}).get("count") or 0)
            mf = int((m.get("main_failed") or {}).get("passes") or 0)
            total_reqs += reqs
            total_fails += mf
            if mf > 0:
                fails.append({"suite": f"smoke-s1 ({cond})", "trial_id": fp.stem, "cause": f"main_failed={mf}"})
        add_prop(props, f"smoke-s1 ({cond})", "http_requests_ok", total_reqs - total_fails, total_reqs)
        lats.append({"suite": f"smoke-s1 ({cond})", "metric": "k6_p50_ms (across runs)", **latency_summary([v for _, v in p50s])})
        lats.append({"suite": f"smoke-s1 ({cond})", "metric": "k6_p95_ms (across runs)", **latency_summary([v for _, v in p95s])})
        for lbl, v in p95s:
            if len(p95s) == 3 and v > 2 * min(x for _, x in p95s):
                outliers.append({"suite": f"smoke-s1 ({cond})", "trial_id": lbl, "reason": f"k6_p95_ms={round(v, 3)} (>2x min run)"})
    return raw_smoke.get("metadata") or {}


def analyze_smoke_s1_clean(props: list[dict], lats: list[dict], fails: list[dict], outliers: list[dict]) -> dict:
    meta = {}
    for cond, pat in (("s1a-healthz", "s1a-healthz-100rps-r?.json"),
                      ("s1b-gw-tracks", "s1b-gw-tracks-100rps-r?.json"),
                      ("s1c-direct-tracks", "s1c-direct-tracks-100rps-r?.json")):
        files = sorted((V2_DIR / "smoke-s1-clean").glob(pat))
        p50s, p95s = [], []
        total_reqs = 0
        total_fails = 0
        not_calm = 0
        for fp in files:
            m = _read_json(fp).get("metrics") or {}
            dur = m.get("http_req_duration{phase:main}") or m.get("http_req_duration{expected_response:true}") or m.get("http_req_duration") or {}
            p50 = dur.get("p(50)")
            p95 = dur.get("p(95)")
            if isinstance(p50, (int, float)):
                p50s.append((fp.stem, float(p50)))
            if isinstance(p95, (int, float)):
                p95s.append((fp.stem, float(p95)))
            reqs = int((m.get("http_reqs") or {}).get("count") or 0)
            mf = int((m.get("main_failed") or {}).get("passes") or 0)
            total_reqs += reqs
            total_fails += mf
            mon_path = fp.with_name(fp.stem + "-host-monitor.json")
            if mon_path.exists():
                mon = _read_json(mon_path)
                if not meta and mon.get("metadata"):
                    meta = mon["metadata"]
                if mon.get("not_calm"):
                    not_calm += 1
                    outliers.append({"suite": f"smoke-s1-clean ({cond})", "trial_id": fp.stem, "reason": "not_calm=True"})
        add_prop(props, f"smoke-s1-clean ({cond})", "http_requests_ok", total_reqs - total_fails, total_reqs)
        add_prop(props, f"smoke-s1-clean ({cond})", "calm_before_run", len(files) - not_calm, len(files))
        lats.append({"suite": f"smoke-s1-clean ({cond})", "metric": "k6_p50_ms (across runs)", **latency_summary([v for _, v in p50s])})
        lats.append({"suite": f"smoke-s1-clean ({cond})", "metric": "k6_p95_ms (across runs)", **latency_summary([v for _, v in p95s])})
        for o in tukey_outliers(p95s, "high"):
            outliers.append({"suite": f"smoke-s1-clean ({cond})", "trial_id": o["label"], "reason": f"k6_p95_ms={o['value']} > hi_fence={o['hi_fence']}"})
    return meta


def analyze_judul(props: list[dict], lats: list[dict], fails: list[dict], outliers: list[dict]) -> dict:
    files = sorted((V2_DIR / "judul-contract").glob("trial-p*.json"))
    n = len(files)
    ok_200 = schema_ok = exact3 = refs_ok = err_5xx = 0
    lat_items: list[tuple[str, float]] = []
    meta = {}
    for fp in files:
        d = _read_json(fp)
        if not meta:
            meta = d.get("metadata") or {}
        rs = d.get("response") or {}
        ev = d.get("evaluation") or {}
        st = rs.get("http_status")
        lat = float(rs.get("latency_ms") or 0.0)
        lat_items.append((fp.stem, lat))
        if st == 200:
            ok_200 += 1
        else:
            fails.append({"suite": "judul-contract", "trial_id": fp.stem, "cause": f"http_{st}"})
        if ev.get("is_5xx"):
            err_5xx += 1
        if ev.get("schema_valid"):
            schema_ok += 1
        else:
            fails.append({"suite": "judul-contract", "trial_id": fp.stem, "cause": "schema_invalid"})
        if ev.get("exactly_3_titles"):
            exact3 += 1
        else:
            outliers.append({"suite": "judul-contract", "trial_id": fp.stem, "reason": f"n_titles={ev.get('n_titles')} (!=3)"})
        if ev.get("has_references"):
            refs_ok += 1
    add_prop(props, "judul-contract", "http_200", ok_200, n)
    add_prop(props, "judul-contract", "schema_valid", schema_ok, n)
    add_prop(props, "judul-contract", "exactly_3_titles", exact3, n)
    add_prop(props, "judul-contract", "has_references", refs_ok, n)
    add_prop(props, "judul-contract", "http_5xx", err_5xx, n)
    lats.append({"suite": "judul-contract", "metric": "latency_ms", **latency_summary([v for _, v in lat_items])})
    for o in tukey_outliers(lat_items, "high"):
        outliers.append({"suite": "judul-contract", "trial_id": o["label"], "reason": f"latency_ms={o['value']} > hi_fence={o['hi_fence']}"})
    return meta


def analyze_microcred(props: list[dict], lats: list[dict], fails: list[dict], outliers: list[dict]) -> dict:
    files = sorted((V2_DIR / "microcred-contract").glob("trial-c*.json"))
    n = len(files)
    comp = recs_ok = deg = head4 = 0
    sec_items: list[tuple[str, float]] = []
    srv_items: list[tuple[str, float]] = []
    meta = {}
    for fp in files:
        d = _read_json(fp)
        if not meta:
            meta = d.get("metadata") or {}
        ev = d.get("evaluation") or {}
        if ev.get("final_status") == "completed":
            comp += 1
        else:
            fails.append({"suite": "microcred-contract", "trial_id": fp.stem, "cause": f"status={ev.get('final_status')}"})
        if ev.get("recs_5_to_10"):
            recs_ok += 1
        else:
            fails.append({"suite": "microcred-contract", "trial_id": fp.stem, "cause": f"n_recommendations={ev.get('n_recommendations')} (outside 5..10)"})
            outliers.append({"suite": "microcred-contract", "trial_id": fp.stem, "reason": f"n_recommendations={ev.get('n_recommendations')} (<5)"})
        if ev.get("degraded"):
            deg += 1
        if (ev.get("summary_headings") or {}).get("all_4_headings_present") or ev.get("all_4_headings_present"):
            head4 += 1
        s2c = ev.get("submit_to_completed_sec")
        if isinstance(s2c, (int, float)):
            sec_items.append((fp.stem, float(s2c) * 1000.0))
        sms = ev.get("server_processing_duration_ms")
        if isinstance(sms, (int, float)):
            srv_items.append((fp.stem, float(sms)))
    add_prop(props, "microcred-contract", "completed", comp, n)
    add_prop(props, "microcred-contract", "recs_5_to_10", recs_ok, n)
    add_prop(props, "microcred-contract", "degraded_true", deg, n)
    add_prop(props, "microcred-contract", "all_4_headings_present", head4, n)
    lats.append({"suite": "microcred-contract", "metric": "submit_to_completed_ms", **latency_summary([v for _, v in sec_items])})
    lats.append({"suite": "microcred-contract", "metric": "server_processing_duration_ms", **latency_summary([v for _, v in srv_items])})
    for o in tukey_outliers(sec_items, "both"):
        outliers.append({"suite": "microcred-contract", "trial_id": o["label"], "reason": f"submit_to_completed_ms={o['value']} (fence [{o['lo_fence']}, {o['hi_fence']}])"})
    return meta


def analyze_matkul(props: list[dict], lats: list[dict], fails: list[dict], outliers: list[dict]) -> dict:
    files = sorted((V2_DIR / "matkul-contract").glob("trial-*.json"))
    n = len(files)
    ok_200 = sch = empty_all = empty_new = inv_all = inv_strict = 0
    lat_items: list[tuple[str, float]] = []
    meta = {}
    for fp in files:
        d = _read_json(fp)
        if not meta:
            meta = d.get("metadata") or {}
        rs = d.get("response") or {}
        ev = d.get("evaluation") or {}
        if rs.get("http_status") == 200:
            ok_200 += 1
        else:
            fails.append({"suite": "matkul-contract", "trial_id": fp.stem, "cause": f"http_{rs.get('http_status')}"})
        if ev.get("schema_valid"):
            sch += 1
        if ev.get("empty_recommendations"):
            empty_all += 1
        if ev.get("empty_new_recommendations"):
            empty_new += 1
        else:
            outliers.append({"suite": "matkul-contract", "trial_id": fp.stem, "reason": f"n_baru={ev.get('n_baru')} with placeholder kode"})
        if ev.get("all_invariants_pass"):
            inv_all += 1
        if ev.get("inv_a_strict_no_lulus_in_all"):
            inv_strict += 1
        else:
            fails.append({"suite": "matkul-contract", "trial_id": fp.stem, "cause": "inv_a_strict_false (SIF203 grade D in ulang)"})
        lat_items.append((fp.stem, float(rs.get("latency_ms") or 0.0)))
    add_prop(props, "matkul-contract", "http_200", ok_200, n)
    add_prop(props, "matkul-contract", "schema_valid", sch, n)
    add_prop(props, "matkul-contract", "empty_recommendations", empty_all, n)
    add_prop(props, "matkul-contract", "empty_new_recommendations", empty_new, n)
    add_prop(props, "matkul-contract", "all_invariants_pass", inv_all, n)
    add_prop(props, "matkul-contract", "inv_a_strict_no_lulus_in_all", inv_strict, n)
    lats.append({"suite": "matkul-contract", "metric": "latency_ms", **latency_summary([v for _, v in lat_items])})
    for o in tukey_outliers(lat_items, "both"):
        outliers.append({"suite": "matkul-contract", "trial_id": o["label"], "reason": f"latency_ms={o['value']}"})
    return meta


def analyze_fault_llm(props: list[dict], lats: list[dict], fails: list[dict], outliers: list[dict]) -> dict:
    files = sorted((V2_DIR / "fault-llm").glob("scenario-*.json"))
    n = len(files)
    j_read = m_read = mc_deg = nonllm_hz = nonllm_tr = rec_all = 0
    j_lats, m_lats, mc_lats = [], [], []
    meta = {}
    for fp in files:
        d = _read_json(fp)
        if not meta:
            meta = d.get("metadata") or {}
        sid = (d.get("scenario") or {}).get("id") or fp.stem
        sv = d.get("services") or {}
        np = d.get("non_llm_probes") or {}
        rc = d.get("recovery") or {}
        if (sv.get("judul") or {}).get("readable_error"):
            j_read += 1
        if (sv.get("matkul") or {}).get("readable_error"):
            m_read += 1
        if (sv.get("microcred") or {}).get("degraded"):
            mc_deg += 1
        else:
            fails.append({"suite": "fault-llm", "trial_id": sid, "cause": f"microcred_not_degraded (status={(sv.get('microcred') or {}).get('final_status')})"})
            outliers.append({"suite": "fault-llm", "trial_id": sid, "reason": "microcred stayed submitted (>260s)"})
        if (np.get("healthz") or {}).get("ok"):
            nonllm_hz += 1
        if (np.get("microcred_tracks") or {}).get("ok"):
            nonllm_tr += 1
        if not (np.get("judul_root") or {}).get("ok"):
            fails.append({"suite": "fault-llm", "trial_id": sid, "cause": f"judul_root_http_{(np.get('judul_root') or {}).get('http_status')}"})
            outliers.append({"suite": "fault-llm", "trial_id": sid, "reason": "judul_root blocked -> HTTP 504"})
        if (rc.get("judul") or {}).get("recovered") and (rc.get("matkul") or {}).get("recovered") and (rc.get("microcred") or {}).get("recovered"):
            rec_all += 1
        else:
            fails.append({"suite": "fault-llm", "trial_id": sid, "cause": "incomplete_recovery_within_window"})
        j_lats.append(float((sv.get("judul") or {}).get("latency_ms") or 0.0))
        m_lats.append(float((sv.get("matkul") or {}).get("latency_ms") or 0.0))
        mc_lats.append(float((sv.get("microcred") or {}).get("latency_ms") or 0.0))
    add_prop(props, "fault-llm", "judul_readable_error", j_read, n)
    add_prop(props, "fault-llm", "matkul_readable_error", m_read, n)
    add_prop(props, "fault-llm", "microcred_degraded_true", mc_deg, n)
    add_prop(props, "fault-llm", "non_llm_healthz_200", nonllm_hz, n)
    add_prop(props, "fault-llm", "non_llm_tracks_200", nonllm_tr, n)
    add_prop(props, "fault-llm", "all_3_services_recovered", rec_all, n)
    lats.append({"suite": "fault-llm (judul)", "metric": "fault_latency_ms", **latency_summary(j_lats)})
    lats.append({"suite": "fault-llm (matkul)", "metric": "fault_latency_ms", **latency_summary(m_lats)})
    lats.append({"suite": "fault-llm (microcred)", "metric": "fault_latency_ms", **latency_summary(mc_lats)})
    return meta


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    props: list[dict] = []
    lats: list[dict] = []
    fails: list[dict] = []
    outliers: list[dict] = []

    metas = {
        "smoke-s1": analyze_smoke_s1(props, lats, fails, outliers),
        "smoke-s1-clean": analyze_smoke_s1_clean(props, lats, fails, outliers),
        "judul-contract": analyze_judul(props, lats, fails, outliers),
        "microcred-contract": analyze_microcred(props, lats, fails, outliers),
        "matkul-contract": analyze_matkul(props, lats, fails, outliers),
        "fault-llm": analyze_fault_llm(props, lats, fails, outliers),
    }

    _write_csv(OUT_DIR / "proportions.csv", ["suite", "metric", "k", "n", "proportion", "wilson_lo_95", "wilson_hi_95"], props)
    _write_csv(OUT_DIR / "latency_stats.csv", ["suite", "metric", "n", "median", "q1", "q3", "iqr", "p95", "min", "max"], lats)
    _write_csv(OUT_DIR / "failures.csv", ["suite", "trial_id", "cause"], fails)
    _write_csv(OUT_DIR / "outliers.csv", ["suite", "trial_id", "reason"], outliers)

    fail_counts = Counter((f["suite"], f["cause"]) for f in fails)
    summary = {
        "generated_at": now_iso(),
        "source_metadata": metas,
        "proportions": props,
        "latency_stats": lats,
        "failure_summary": [{"suite": s, "cause": c, "count": cnt} for (s, c), cnt in sorted(fail_counts.items())],
        "failures": fails,
        "outliers": outliers,
    }
    (OUT_DIR / "analysis-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote analysis CSVs & JSON to {OUT_DIR}")
    print(f"Proportions: {len(props)} | Latency rows: {len(lats)} | Failures: {len(fails)} | Outliers: {len(outliers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Uji flag degraded saat RAG lancar vs skoring esai gagal (Prompt E).

Menggunakan mock-llm compose override (gateway/tests/fault/docker-compose.mock-llm.yml)
dan pola jawaban good deterministik (Q1..Q3='C', Q7..Q10 ala c01) agar RAG berjalan lancar.
Menjalankan baseline ok (2x) lalu http_429, http_500, unreachable, invalid_json masing-masing 5x.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parents[1] / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from gateway import GatewayClient, mask  # noqa: E402
from meta import collect_metadata, now_iso  # noqa: E402
from microcred_contract_run import _pick_essay  # noqa: E402
from stats import wilson  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]
COMPOSE_BASE = REPO_ROOT / "docker-compose.yml"
COMPOSE_MOCK = REPO_ROOT / "gateway" / "tests" / "fault" / "docker-compose.mock-llm.yml"
MC_PATTERNS_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "microcred-patterns.json"
OUT_DIR = Path(__file__).resolve().parent
MOCK_CTRL = "http://127.0.0.1:18080"

SCENARIO_PLAN = [
    ("baseline_ok", 2),
    ("http_429", 5),
    ("http_500", 5),
    ("unreachable", 5),
    ("invalid_json", 5),
]


def run_cmd(args: list[str], timeout: int = 180) -> tuple[int, str]:
    p = subprocess.run(args, cwd=REPO_ROOT, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + "\n" + p.stderr).strip()


def compose_mock_cmd(*subargs: str) -> list[str]:
    return ["docker", "compose", "-f", str(COMPOSE_BASE), "-f", str(COMPOSE_MOCK), *subargs]


def wait_stack_healthy(expect_mock: bool = True, max_sec: int = 180) -> tuple[bool, float]:
    t0 = time.perf_counter()
    expected_min = 10 if expect_mock else 9
    while time.perf_counter() - t0 < max_sec:
        rc, out = run_cmd([
            "docker", "ps", "-a", "--filter", "label=com.docker.compose.project=superapp",
            "--format", "{{.Names}}|{{.State}}|{{.Status}}",
        ])
        if rc == 0:
            lines = [l for l in out.splitlines() if l.strip()]
            ok = len(lines) >= expected_min
            for l in lines:
                parts = l.split("|")
                if len(parts) < 3:
                    ok = False
                    break
                name, state, status = parts[0], parts[1], parts[2]
                if not expect_mock and "mock-llm" in name:
                    continue
                if state != "running" or "unhealthy" in status or "health: starting" in status:
                    ok = False
                    break
            if ok:
                return True, round(time.perf_counter() - t0, 2)
        time.sleep(2)
    return False, round(time.perf_counter() - t0, 2)


def set_mock_mode(mode: str) -> dict:
    with urllib.request.urlopen(f"{MOCK_CTRL}/_control?mode={mode}", timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def build_clean_rag_good_answers(questions: list[dict], pattern: dict) -> list[dict]:
    """Bangun jawaban deterministik good + jawaban teori benar ('C') + profil ala c01."""
    answers: list[dict] = []
    for q in questions:
        qtype = q.get("question_type")
        seq = q.get("sequence")
        ans: dict = {"question_id": q["id"]}
        if qtype == "theoretical":
            # Verifikasi DB: sequence 1, 2, 3 pada backend-engineer memiliki correct_answer='C'
            ans["selected_option"] = "C"
            ans["selected_option_id"] = "C"
        elif qtype == "essay":
            ans["answer_text"] = _pick_essay(q.get("prompt", ""), pattern)
        else:
            md = q.get("metadata") or {}
            caps = md.get("captures") or []
            dim = str(md.get("dimension") or "")
            if "project_count" in caps or seq == 7:
                ans["project_count"] = 3
                ans["selected_options"] = ["personal", "kampus"]
                ans["project_contexts"] = ["personal", "kampus"]
            elif dim == "tech-preferences" or seq == 8:
                vals = ["kubernetes", "docker", "gcp"]
                ans["selected_options"] = vals
                ans["answer_text"] = ", ".join(vals)
            elif dim == "content-duration" or seq == 9:
                ans["selected_option"] = "D"  # Any duration
            else:
                ans["selected_option"] = "C"  # Keduanya (Paid & Free)
        answers.append(ans)
    return answers


def run_single_assessment(mc_pattern: dict, poll_timeout: float = 120.0) -> dict:
    client = GatewayClient(timeout=120.0)
    client.register_and_login()

    r_start = client.request("POST", "/api/micro-cred/assessments/start", {"role_slug": "backend-engineer"})
    if r_start.status != 200:
        return {"ok": False, "error": f"start HTTP {r_start.status}: {mask(r_start.body, 300)}"}
    sj = r_start.json()
    aid = sj["assessment_id"]
    answers = build_clean_rag_good_answers(sj.get("questions") or [], mc_pattern)

    t0 = time.perf_counter()
    r_sub = client.request("POST", f"/api/micro-cred/assessments/{aid}/submit", {"responses": answers})
    if r_sub.status != 200:
        return {"ok": False, "assessment_id": aid, "error": f"submit HTTP {r_sub.status}: {mask(r_sub.body, 300)}"}

    final_status = "timeout"
    last_status = None
    while time.perf_counter() - t0 < poll_timeout:
        r_st = client.request("GET", f"/api/micro-cred/assessments/{aid}/status")
        if r_st.status == 200:
            last_status = r_st.json()
            final_status = last_status.get("status")
            if final_status in ("completed", "failed"):
                break
        time.sleep(1.5)
    elapsed_sec = round(time.perf_counter() - t0, 3)

    r_res = client.request("GET", f"/api/micro-cred/assessments/{aid}/result")
    res_j = r_res.json() if r_res.status == 200 else {}
    sb = res_j.get("score_breakdown") or {}
    essay_obj = sb.get("essay") or {}
    theo_obj = sb.get("theoretical") or {}
    prof_obj = sb.get("profile") or {}
    rt = res_j.get("rag_traces") or {}
    readiness = rt.get("readiness") or {}
    recs = res_j.get("recommendations") or []

    return {
        "ok": True,
        "assessment_id": aid,
        "submit_http_status": r_sub.status,
        "result_http_status": r_res.status,
        "final_status": final_status,
        "submit_to_completed_sec": elapsed_sec,
        "degraded": res_j.get("degraded"),
        "rag_degraded": rt.get("degraded"),
        "rag_match_count": rt.get("match_count"),
        "readiness_tier": readiness.get("readiness_tier"),
        "force_foundation": readiness.get("force_foundation"),
        "theoretical_score": theo_obj.get("score") if isinstance(theo_obj, dict) else None,
        "profile_score": prof_obj.get("score") if isinstance(prof_obj, dict) else None,
        "essay_score": essay_obj.get("score") if isinstance(essay_obj, dict) else None,
        "overall_score": res_j.get("overall_score"),
        "n_recommendations": len(recs),
        "status_response": last_status,
        "result_response": res_j,
    }


def fetch_api_logs_by_aid(aids: set[str], tail_lines: int = 3500) -> dict[str, list[dict]]:
    p = subprocess.run(
        ["docker", "compose", "logs", "--tail", str(tail_lines), "microcred-api"],
        cwd=REPO_ROOT,
        capture_output=True,
    )
    raw = (p.stdout or b"") + (p.stderr or b"")
    text = raw.decode("utf-8", errors="replace")
    by_aid: dict[str, list[dict]] = {aid: [] for aid in aids}
    for line in text.splitlines():
        idx = line.find("{")
        if idx == -1:
            continue
        try:
            obj = json.loads(line[idx:])
        except Exception:
            continue
        if isinstance(obj, dict):
            aid = obj.get("assessment_id")
            if aid and str(aid) in by_aid:
                by_aid[str(aid)].append(obj)
    return by_aid


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mc_pattern = json.loads(MC_PATTERNS_PATH.read_text(encoding="utf-8"))["patterns"][0]

    print("1. Menyalakan stack dengan override mock-llm...")
    rc_b, out_b = run_cmd(compose_mock_cmd("build", "mock-llm"), timeout=180)
    if rc_b != 0:
        print(f"ERROR build mock-llm: {out_b}", file=sys.stderr)
        return 1
    rc_u, out_u = run_cmd(compose_mock_cmd("up", "-d"), timeout=180)
    if rc_u != 0:
        print(f"ERROR up mock-llm: {out_u}", file=sys.stderr)
        return 1
    ok, el = wait_stack_healthy(expect_mock=True, max_sec=180)
    print(f"   Stack healthy={ok} ({el}s)")
    if not ok:
        return 1

    meta = collect_metadata(scope="degraded-flag")
    meta["run_started_at"] = now_iso()

    runs: list[dict] = []
    try:
        seq = 0
        for scenario, count in SCENARIO_PLAN:
            print(f"\n=== Skenario: {scenario} ({count}x) ===")
            if scenario == "unreachable":
                run_cmd(compose_mock_cmd("stop", "mock-llm"), timeout=60)
            else:
                mode = "ok" if scenario == "baseline_ok" else scenario
                set_mock_mode(mode)

            batch_runs = []
            for rep in range(1, count + 1):
                seq += 1
                res = run_single_assessment(mc_pattern, poll_timeout=180.0)
                rec = {
                    "metadata": {**meta, "recorded_at": now_iso(), "sequence": seq},
                    "scenario": scenario,
                    "repetition": rep,
                    **res,
                }
                runs.append(rec)
                batch_runs.append(rec)
                print(
                    f"  [{seq}] {scenario} r{rep}/{count}: status={res.get('final_status')} "
                    f"degraded={res.get('degraded')} rag_degraded={res.get('rag_degraded')} "
                    f"essay={res.get('essay_score')} recs={res.get('n_recommendations')} "
                    f"({res.get('submit_to_completed_sec')}s)"
                )
                time.sleep(1.5)

            if scenario == "unreachable":
                run_cmd(compose_mock_cmd("start", "mock-llm"), timeout=60)
                wait_stack_healthy(expect_mock=True, max_sec=60)
                set_mock_mode("ok")

            # Audit log per skenario memakai --tail 1000 agar tidak terpotong buffer
            batch_aids = {str(r["assessment_id"]) for r in batch_runs if r.get("assessment_id")}
            logs_by_aid = fetch_api_logs_by_aid(batch_aids, tail_lines=1000)

            for r in batch_runs:
                aid = str(r.get("assessment_id") or "")
                evs = logs_by_aid.get(aid, [])
                comp = next((e for e in evs if e.get("event") == "essay_scoring_completed"), None)
                unexp = next((e for e in evs if e.get("event") == "essay_scoring_unexpected_error"), None)
                n_fallback_ev = sum(1 for e in evs if e.get("event") == "essay_scoring_fallback_used")
                n_fail_ev = sum(1 for e in evs if e.get("event") == "essay_scoring_failed")
                rag_fb = sum(1 for e in evs if e.get("event") == "rag_fallback_activated")

                failed_cnt = comp.get("failed_count") if comp else (3 if unexp else None)
                fallback_cnt = comp.get("fallback_count") if comp else (0 if unexp else None)
                essay_failed = bool((failed_cnt or 0) > 0 or (fallback_cnt or 0) > 0 or unexp is not None or n_fail_ev > 0)
                silent_masking = bool(essay_failed and r.get("degraded") is False and r.get("rag_degraded") is False)

                r["log_audit"] = {
                    "matched_events_count": len(evs),
                    "event_names": [e.get("event") for e in evs],
                    "essay_scoring_completed": comp,
                    "essay_scoring_unexpected_error": unexp,
                    "essay_scoring_failed_events": n_fail_ev,
                    "essay_scoring_fallback_used_events": n_fallback_ev,
                    "rag_fallback_activated_events": rag_fb,
                    "essay_failed_count": failed_cnt,
                    "essay_fallback_count": fallback_cnt,
                    "essay_scoring_failed": essay_failed,
                    "essay_failed_while_both_degraded_false": silent_masking,
                }

                fname = f"run-{r['scenario']}-r{r['repetition']:02d}.json"
                (OUT_DIR / fname).write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")

    finally:
        print("\nMemulihkan stack normal...")
        run_cmd(compose_mock_cmd("rm", "-sf", "mock-llm"), timeout=60)
        run_cmd(["docker", "compose", "-f", str(COMPOSE_BASE), "up", "-d"], timeout=180)
        ok_r, el_r = wait_stack_healthy(expect_mock=False, max_sec=180)
        print(f"   Stack normal healthy={ok_r} ({el_r}s)")

    meta["run_finished_at"] = now_iso()

    # Tulis runs.csv
    csv_path = OUT_DIR / "runs.csv"
    fields = [
        "sequence", "scenario", "repetition", "assessment_id", "final_status", "submit_to_completed_sec",
        "degraded", "rag_degraded", "readiness_tier", "theoretical_score", "profile_score", "essay_score",
        "n_recommendations", "essay_failed_count", "essay_fallback_count", "essay_scoring_failed",
        "essay_failed_while_both_degraded_false", "commit_hash", "recorded_at", "llm_model",
    ]
    llm_str = "; ".join(f"{k}={v}" for k, v in (meta.get("llm_model") or {}).items())
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in runs:
            la = r.get("log_audit") or {}
            md = r["metadata"]
            w.writerow({
                "sequence": md["sequence"],
                "scenario": r["scenario"],
                "repetition": r["repetition"],
                "assessment_id": r.get("assessment_id"),
                "final_status": r.get("final_status"),
                "submit_to_completed_sec": r.get("submit_to_completed_sec"),
                "degraded": r.get("degraded"),
                "rag_degraded": r.get("rag_degraded"),
                "readiness_tier": r.get("readiness_tier"),
                "theoretical_score": r.get("theoretical_score"),
                "profile_score": r.get("profile_score"),
                "essay_score": r.get("essay_score"),
                "n_recommendations": r.get("n_recommendations"),
                "essay_failed_count": la.get("essay_failed_count"),
                "essay_fallback_count": la.get("essay_fallback_count"),
                "essay_scoring_failed": la.get("essay_scoring_failed"),
                "essay_failed_while_both_degraded_false": la.get("essay_failed_while_both_degraded_false"),
                "commit_hash": md["commit_hash"],
                "recorded_at": md["recorded_at"],
                "llm_model": llm_str,
            })

    # Ringkasan per skenario
    by_scen: dict[str, dict] = {}
    for scen, _ in SCENARIO_PLAN:
        sub = [r for r in runs if r["scenario"] == scen]
        n = len(sub)
        by_scen[scen] = {
            "n": n,
            "completed": wilson(sum(1 for r in sub if r.get("final_status") == "completed"), n),
            "degraded_true": wilson(sum(1 for r in sub if r.get("degraded") is True), n),
            "rag_degraded_true": wilson(sum(1 for r in sub if r.get("rag_degraded") is True), n),
            "essay_scoring_failed": wilson(sum(1 for r in sub if (r.get("log_audit") or {}).get("essay_scoring_failed")), n),
            "essay_failed_while_both_degraded_false": wilson(
                sum(1 for r in sub if (r.get("log_audit") or {}).get("essay_failed_while_both_degraded_false")), n
            ),
            "essay_scores": [r.get("essay_score") for r in sub],
            "n_recommendations": [r.get("n_recommendations") for r in sub],
        }

    fault_runs = [r for r in runs if r["scenario"] != "baseline_ok"]
    nf = len(fault_runs)
    summary = {
        "metadata": meta,
        "by_scenario": by_scen,
        "fault_aggregate": {
            "n": nf,
            "degraded_true": wilson(sum(1 for r in fault_runs if r.get("degraded") is True), nf),
            "rag_degraded_true": wilson(sum(1 for r in fault_runs if r.get("rag_degraded") is True), nf),
            "essay_scoring_failed": wilson(sum(1 for r in fault_runs if (r.get("log_audit") or {}).get("essay_scoring_failed")), nf),
            "essay_failed_while_both_degraded_false": wilson(
                sum(1 for r in fault_runs if (r.get("log_audit") or {}).get("essay_failed_while_both_degraded_false")), nf
            ),
        },
        "silent_masking_runs": [
            {"sequence": r["metadata"]["sequence"], "scenario": r["scenario"], "assessment_id": r.get("assessment_id")}
            for r in runs if (r.get("log_audit") or {}).get("essay_failed_while_both_degraded_false")
        ],
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSelesai! Data disimpan ke {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

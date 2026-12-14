"""Uji kontrak microcred lewat gateway: 30 siklus penuh berurutan dengan 4 pola jawaban esai.

Alur per siklus (dari gateway/tests/e2e-flow.ps1 & services/microcred/src/api/routes/assessments.py):
1. Register & login mahasiswa baru via gateway -> JWT
2. POST /api/micro-cred/assessments/start (role_slug=backend-engineer)
3. Jawab seluruh soal (theoretical, profile, essay sesuai pola rotasi)
4. POST /api/micro-cred/assessments/{id}/submit
5. Polling GET /api/micro-cred/assessments/{id}/status tiap 2s hingga completed/failed/timeout
6. GET /api/micro-cred/assessments/{id}/result
7. Periksa log container microcred-api & microcred-worker untuk assessment_id tersebut.

Pemakaian: python gateway/tests/v2/harness/microcred_contract_run.py [--cycles 30] [--pause 2]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import meta  # noqa: E402
from harness.gateway import GatewayClient, mask  # noqa: E402
from harness.results_io import write_trial  # noqa: E402
from harness.safety import AbortMonitor  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "microcred-contract"
FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "microcred-patterns.json"
REPO_ROOT = Path(__file__).resolve().parents[4]

HEADING_PATTERNS = {
    "theory": re.compile(r"\*\*\s*(Theory|Teori)\s*:?\s*\*\*\s*:?", re.IGNORECASE),
    "essay": re.compile(r"\*\*\s*(Essay Quality|Kualitas Esai)\s*:?\s*\*\*\s*:?", re.IGNORECASE),
    "profile": re.compile(r"\*\*\s*(Profile Alignment|Kesesuaian Profil)\s*:?\s*\*\*\s*:?", re.IGNORECASE),
    "readiness": re.compile(r"\*\*\s*(Readiness Assessment|Penilaian Kesiapan)\s*:?\s*\*\*\s*:?", re.IGNORECASE),
}

LOG_ERROR_MARKERS = (
    "essay_scoring_fallback_used",
    "essay_scoring_fallback_failed",
    "pipeline_job_failed",
    "gpt_rate_limited",
    "gpt_api_error",
    "gpt_timeout",
    "rule_fallback",
)


def _utc_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pick_essay(prompt: str, pattern: dict) -> str:
    for kw, ans in (pattern.get("essays_by_keyword") or {}).items():
        if kw.lower() in (prompt or "").lower():
            return ans
    return pattern.get("default_essay", "")


def build_answers(questions: list[dict], pattern: dict, rng: random.Random) -> list[dict]:
    answers: list[dict] = []
    for q in questions:
        qtype = q.get("question_type")
        ans: dict = {"question_id": q["id"]}
        if qtype == "essay":
            ans["answer_text"] = _pick_essay(q.get("prompt", ""), pattern)
        elif qtype == "theoretical":
            ids = [o["id"] for o in (q.get("options") or []) if isinstance(o, dict) and "id" in o]
            pick = rng.choice(ids) if ids else ""
            ans["selected_option"] = pick
            ans["selected_option_id"] = pick
        else:
            md = q.get("metadata") or {}
            caps = md.get("captures") or []
            opts = [o for o in (q.get("options") or []) if o]
            acc = md.get("accepted_values") or []
            if "project_count" in caps:
                ctx = list(acc[:2])
                ans["project_count"] = 3
                ans["selected_options"] = ctx
                ans["project_contexts"] = ctx
            elif len(opts) == 0:
                k = min(3, len(acc))
                vals = rng.sample(acc, k) if k > 0 else []
                ans["selected_options"] = vals
                ans["answer_text"] = ", ".join(str(v) for v in vals)
            else:
                ids = [o["id"] for o in opts if isinstance(o, dict) and "id" in o]
                ans["selected_option"] = rng.choice(ids) if ids else ""
        answers.append(ans)
    return answers


def _docker_logs_since(service: str, since_utc: str) -> list[str]:
    try:
        p = subprocess.run(
            ["docker", "compose", "logs", "--no-log-prefix", "--since", since_utc, service],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30,
        )
        if p.returncode != 0:
            return []
        return [mask(line, 500) for line in (p.stdout or "").splitlines() if line.strip()]
    except Exception:  # noqa: BLE001
        return []


def inspect_essay_failure_from_result_and_logs(
    assessment_id: str | None,
    status_body: dict | None,
    result_body: dict | None,
    api_lines: list[str],
    worker_lines: list[str],
) -> dict:
    # 1. Periksa jobs dari /status
    failed_jobs = []
    if isinstance(status_body, dict):
        for j in (status_body.get("jobs") or []):
            if isinstance(j, dict) and (j.get("status") == "failed" or j.get("error")):
                failed_jobs.append({"job_type": j.get("job_type"), "status": j.get("status"), "error": j.get("error")})

    # 2. Periksa score_breakdown.essay dari /result
    sb = (result_body or {}).get("score_breakdown") if isinstance(result_body, dict) else None
    essay_sb = sb.get("essay") if isinstance(sb, dict) else None
    sb_fallback = False
    if isinstance(essay_sb, dict):
        if (essay_sb.get("fallback_count") or 0) > 0:
            sb_fallback = True
        if str(essay_sb.get("status", "")).lower() in ("failed", "fallback", "degraded"):
            sb_fallback = True
        for item in (essay_sb.get("breakdown") or essay_sb.get("scores") or []):
            if isinstance(item, dict) and (
                item.get("scoring_method") == "rule_fallback" or item.get("model") == "rule-fallback"
            ):
                sb_fallback = True

    # 3. Periksa log microcred-api dan microcred-worker yang menyebut assessment_id ini
    rel_api = [l for l in api_lines if assessment_id and assessment_id in l]
    rel_worker = [l for l in worker_lines if assessment_id and assessment_id in l]
    matched_markers: list[str] = []
    for line in rel_api + rel_worker:
        low = line.lower()
        for m in LOG_ERROR_MARKERS:
            if m in low and m not in matched_markers:
                matched_markers.append(m)
        if "fallback_count=" in low and "fallback_count=0" not in low and "fallback_count>0" not in matched_markers:
            matched_markers.append("fallback_count>0")

    essay_failed = bool(failed_jobs or sb_fallback or matched_markers)
    return {
        "essay_scoring_failed_or_fallback": essay_failed,
        "failed_jobs": failed_jobs,
        "score_breakdown_fallback": sb_fallback,
        "log_markers": matched_markers,
        "api_log_lines_for_assessment": rel_api[:20],
        "worker_log_lines_for_assessment": rel_worker[:20],
    }


def check_summary_headings(summary_text: str | None) -> dict:
    txt = summary_text or ""
    found = {k: bool(pat.search(txt)) for k, pat in HEADING_PATTERNS.items()}
    return {
        **found,
        "all_4_headings_present": all(found.values()),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=30)
    ap.add_argument("--pause", type=float, default=2.0)
    ap.add_argument("--poll-timeout", type=float, default=120.0)
    args = ap.parse_args()

    ok, problems = meta.stack_health()
    if not ok:
        print("ABORT: stack belum healthy: " + "; ".join(problems))
        return 2

    fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
    patterns = fx["patterns"]
    role_slug = fx["role_slug"]
    rng = random.Random(20261214)

    run_meta = meta.collect_metadata("microcred-contract")
    run_meta["run_started_at"] = meta.now_iso()
    run_meta["run_started_utc"] = _utc_iso()
    run_meta["planned_cycles"] = args.cycles
    run_meta["pause_sec"] = args.pause
    run_meta["poll_timeout_sec"] = args.poll_timeout
    print(f"Commit {run_meta['commit_hash'][:7]} | model {run_meta['llm_model']} | {args.cycles} siklus, jeda {args.pause}s")

    monitor = AbortMonitor()
    abort_reason = None
    executed = 0

    for cyc in range(1, args.cycles + 1):
        pattern = patterns[(cyc - 1) % len(patterns)]
        pat_id = pattern["id"]
        cyc_started = meta.now_iso()
        cyc_since_utc = _utc_iso()

        client = GatewayClient(timeout=120.0)
        step_err = None
        reg_ok = False
        start_status = submit_status = result_status = 0
        assessment_id = None
        final_status = "error"
        submit_to_completed_sec = None
        last_status_body = None
        result_body = None
        last_http_status = 0
        last_raw_body = ""

        try:
            client.register_and_login()
            reg_ok = True
        except RuntimeError as e:
            step_err = str(e)
            final_status = "auth_failed"

        if reg_ok:
            r_start = client.request("POST", "/api/micro-cred/assessments/start", {"role_slug": role_slug})
            start_status = r_start.status
            last_http_status, last_raw_body = r_start.status, r_start.body
            if r_start.status != 200:
                final_status = "start_failed"
                step_err = f"start HTTP {r_start.status}: {r_start.error or mask(r_start.body, 300)}"
            else:
                sj = r_start.json()
                assessment_id = sj.get("assessment_id")
                answers = build_answers(sj.get("questions") or [], pattern, rng)
                t_submit = time.perf_counter()
                r_sub = client.request("POST", f"/api/micro-cred/assessments/{assessment_id}/submit",
                                       {"responses": answers})
                submit_status = r_sub.status
                last_http_status, last_raw_body = r_sub.status, r_sub.body
                if r_sub.status >= 300 or r_sub.status == 0:
                    final_status = "submit_failed"
                    step_err = f"submit HTTP {r_sub.status}: {r_sub.error or mask(r_sub.body, 300)}"
                else:
                    # Polling /status hingga completed, failed, atau timeout
                    polled_final = None
                    while (time.perf_counter() - t_submit) < args.poll_timeout:
                        r_st = client.request("GET", f"/api/micro-cred/assessments/{assessment_id}/status")
                        last_http_status, last_raw_body = r_st.status, r_st.body
                        if r_st.status == 200:
                            try:
                                last_status_body = r_st.json()
                                st_val = last_status_body.get("status")
                                if st_val in ("completed", "failed"):
                                    polled_final = st_val
                                    break
                            except ValueError:
                                pass
                        time.sleep(2.0)
                    submit_to_completed_sec = round(time.perf_counter() - t_submit, 3)
                    final_status = polled_final or "timeout"
                    if final_status != "completed":
                        step_err = f"polling berakhir dengan status={final_status}"

                    r_res = client.request("GET", f"/api/micro-cred/assessments/{assessment_id}/result")
                    result_status = r_res.status
                    if r_res.status == 200:
                        try:
                            result_body = r_res.json()
                        except ValueError as e:
                            step_err = f"result bukan JSON: {e}"
                    else:
                        step_err = (step_err or "") + f"; result HTTP {r_res.status}"

        # Ambil log container sejak siklus dimulai
        api_lines = _docker_logs_since("microcred-api", cyc_since_utc)
        worker_lines = _docker_logs_since("microcred-worker", cyc_since_utc)
        essay_diag = inspect_essay_failure_from_result_and_logs(
            assessment_id, last_status_body, result_body, api_lines, worker_lines,
        )

        recs = (result_body or {}).get("recommendations") or [] if isinstance(result_body, dict) else []
        n_recs = len(recs)
        degraded = bool((result_body or {}).get("degraded", False)) if isinstance(result_body, dict) else bool(
            (last_status_body or {}).get("degraded", False) if isinstance(last_status_body, dict) else False
        )
        headings = check_summary_headings((result_body or {}).get("summary") if isinstance(result_body, dict) else None)
        srv_ms = (result_body or {}).get("processing_duration_ms") if isinstance(result_body, dict) else None

        essay_failed_not_degraded = bool(essay_diag["essay_scoring_failed_or_fallback"] and not degraded)
        is_cycle_error = final_status != "completed" or result_status != 200

        trial = {
            "metadata": {**run_meta, "recorded_at": meta.now_iso()},
            "cycle": {
                "sequence": cyc,
                "pattern_id": pat_id,
                "started_at": cyc_started,
                "since_utc": cyc_since_utc,
                "assessment_id": assessment_id,
            },
            "http": {
                "register_login_ok": reg_ok,
                "start_status": start_status,
                "submit_status": submit_status,
                "result_status": result_status,
            },
            "status_response": last_status_body,
            "result_response": result_body,
            "evaluation": {
                "final_status": final_status,
                "submit_to_completed_sec": submit_to_completed_sec,
                "server_processing_duration_ms": srv_ms,
                "n_recommendations": n_recs,
                "recs_5_to_10": (5 <= n_recs <= 10),
                "degraded": degraded,
                "essay_scoring_failed_or_fallback": essay_diag["essay_scoring_failed_or_fallback"],
                "essay_failed_and_not_degraded": essay_failed_not_degraded,
                "essay_diagnostics": essay_diag,
                "summary_headings": headings,
                "error_message": step_err,
            },
        }
        write_trial(OUT_DIR, f"trial-c{cyc:02d}-{pat_id}", trial)
        executed += 1
        print(
            f"[{cyc:02d}/{args.cycles}] {pat_id:<10} status={final_status:<9} "
            f"t={str(submit_to_completed_sec):>6}s recs={n_recs} degraded={degraded} "
            f"essay_fail={essay_diag['essay_scoring_failed_or_fallback']} h4={headings['all_4_headings_present']}"
            + (f" ERR={step_err[:70]}" if step_err else "")
        )

        # Cek kuota/rate-limit baik di HTTP maupun di log container
        combined_err_txt = last_raw_body + "\n" + "\n".join(essay_diag["api_log_lines_for_assessment"])
        reason = monitor.check(is_cycle_error, last_http_status, combined_err_txt if (is_cycle_error or essay_diag["essay_scoring_failed_or_fallback"]) else "")
        if reason:
            abort_reason = reason
            break
        if cyc < args.cycles:
            time.sleep(args.pause)

    # Catat log microcred-worker secara menyeluruh sejak run dimulai (untuk Cek #4)
    worker_all = _docker_logs_since("microcred-worker", run_meta["run_started_utc"])
    api_all = _docker_logs_since("microcred-api", run_meta["run_started_utc"])
    worker_job_lines = [l for l in worker_all if any(k in l for k in ("score_essay", "generate_recommendations", "Starting job", "Job OK", "rq.worker"))]
    api_job_lines = [l for l in api_all if any(k in l for k in ("score_essay", "generate_recommendations", "gpt_scoring", "fusion_complete", "rag_"))]

    run_meta["run_finished_at"] = meta.now_iso()
    run_meta["executed_cycles"] = executed
    run_meta["aborted"] = abort_reason is not None
    run_meta["abort_reason"] = abort_reason
    run_meta["worker_observation"] = {
        "microcred_worker_total_log_lines_since_start": len(worker_all),
        "microcred_worker_job_lines_count": len(worker_job_lines),
        "microcred_worker_sample_lines": worker_all[:30],
        "microcred_api_pipeline_lines_count": len(api_job_lines),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "run-meta.json").write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if abort_reason:
        print(f"\nUJI DIHENTIKAN: {abort_reason} (dijalankan {executed}/{args.cycles}).")
    from harness import microcred_contract_summarize
    microcred_contract_summarize.main()
    return 1 if abort_reason else 0


if __name__ == "__main__":
    sys.exit(main())

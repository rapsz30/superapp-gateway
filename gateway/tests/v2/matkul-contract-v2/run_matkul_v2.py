"""Execute 5 synthetic KHS profiles x 5 reps sequentially through NGINX gateway for matkul-contract-v2."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parents[1] / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from gateway import GatewayClient  # noqa: E402
from matkul_contract_run import (  # noqa: E402
    PANDUAN_PDF_PATH,
    build_rekomendasi_payload,
    upload_panduan_via_gateway,
)
from meta import collect_metadata, now_iso  # noqa: E402
from safety import AbortMonitor  # noqa: E402
from summarize_matkul_v2 import (  # noqa: E402
    build_summary_v2,
    evaluate_trial_v2,
    load_panduan_lookup,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
SYN_FIXTURES_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "matkul-synthetic-profiles.json"
OUT_DIR = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Run matkul-contract-v2 (5 synthetic profiles x 5 reps)")
    parser.add_argument("--reps", type=int, default=5)
    parser.add_argument("--pause", type=float, default=2.0)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata = collect_metadata("matkul")
    profiles_doc = json.loads(SYN_FIXTURES_PATH.read_text(encoding="utf-8"))
    profiles = profiles_doc["profiles"]
    panduan_all, panduan_concrete, _ = load_panduan_lookup(OUT_DIR / "panduan-courses.json")

    client = GatewayClient(base=args.base_url, timeout=180.0)
    client.register_and_login()
    print("[auth] registered+logged in via gateway", flush=True)

    p_status, p_lat, p_bytes, panduan_text, p_err = upload_panduan_via_gateway(client, PANDUAN_PDF_PATH)
    print(
        f"[panduan] extract-upload status={p_status} latency={p_lat:.1f}ms pdf_bytes={p_bytes} chars={len(panduan_text)} err={p_err}",
        flush=True,
    )
    if p_status != 200 or not panduan_text.strip():
        raise RuntimeError(f"Gagal extract-upload panduan via gateway: status={p_status}, err={p_err}")

    (OUT_DIR / "panduan-extracted-meta.json").write_text(
        json.dumps(
            {
                "metadata": metadata,
                "panduan_pdf": str(PANDUAN_PDF_PATH),
                "panduan_pdf_bytes": p_bytes,
                "extract_upload_status": p_status,
                "extract_upload_latency_ms": round(p_lat, 2),
                "extracted_chars": len(panduan_text),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monitor = AbortMonitor(window=10, max_error_rate=0.30)
    aborted_reason: str | None = None
    total_calls = len(profiles) * args.reps
    idx = 0

    for profile in profiles:
        pid = profile["profile_id"]
        cat = profile["category"]
        for rep in range(1, args.reps + 1):
            idx += 1
            client.ensure_fresh_token()
            started_at = now_iso()
            payload = build_rekomendasi_payload(profile, panduan_text)
            payload_bytes = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

            resp = client.request("POST", "/api/matkul-recommender/rekomendasi", payload)
            parsed_body = None
            err_msg = resp.error
            try:
                parsed_body = resp.json()
            except Exception:
                parsed_body = None

            http_status = int(resp.status or 0)
            latency_ms = round(float(resp.latency_ms or 0.0), 2)
            token_usage = None
            if isinstance(parsed_body, dict):
                token_usage = parsed_body.get("usage") or parsed_body.get("token_usage")

            ev = evaluate_trial_v2(profile, parsed_body, panduan_all, panduan_concrete)
            trial_doc = {
                "metadata": metadata,
                "trial": {
                    "profile_id": pid,
                    "category": cat,
                    "repetition": rep,
                    "started_at": started_at,
                    "endpoint": "/api/matkul-recommender/rekomendasi",
                    "request_body_bytes": payload_bytes,
                    "panduan_pdf_bytes": p_bytes,
                },
                "response": {
                    "http_status": http_status,
                    "latency_ms": latency_ms,
                    "token_usage": token_usage,
                    "error_message": err_msg,
                    "body": parsed_body if parsed_body is not None else resp.body,
                },
                "evaluation_v2": ev,
            }
            trial_path = OUT_DIR / f"trial-{pid}-r{rep:02d}.json"
            trial_path.write_text(json.dumps(trial_doc, indent=2, ensure_ascii=False), encoding="utf-8")

            print(
                f"[{idx:02d}/{total_calls}] {pid} r{rep:02d}: status={http_status} lat={latency_ms:.0f}ms "
                f"schema={ev['schema_valid']} n={ev['n_recommendations']} (u={ev['n_ulang']},b={ev['n_baru']}) "
                f"ph_baru={ev['n_placeholder_kode_baru']} a'={ev['inv_a_prime_no_passed_name_in_baru']} "
                f"e'_baru={ev['inv_e_prime_baru_in_panduan']}",
                flush=True,
            )

            reason = monitor.check(http_status != 200, http_status, str(resp.body or err_msg or ""))
            if reason:
                aborted_reason = reason
                print(f"[ABORT] {reason}", flush=True)
                break

            if idx < total_calls:
                time.sleep(args.pause)
        if aborted_reason:
            break

    meta_out = {
        **metadata,
        "scope": "matkul-contract-v2",
        "reps_requested": args.reps,
        "pause_seconds": args.pause,
        "total_trials_executed": idx,
        "aborted_reason": aborted_reason,
        "old_campuran_trials_included": 5,
    }
    (OUT_DIR / "run-meta.json").write_text(json.dumps(meta_out, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = build_summary_v2(OUT_DIR, include_old_campuran=True)
    print(f"[done] wrote summary for combined_n={summary['combined_n30']['n']} trials", flush=True)
    return 1 if aborted_reason else 0


if __name__ == "__main__":
    raise SystemExit(main())

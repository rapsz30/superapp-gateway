"""Uji kontrak judul lewat gateway: 10 profil x 5 ulangan = 50 panggilan, berurutan (tanpa paralelisme).

Endpoint: POST /api/judul-recommender/get-recommendations  body {"interests": str}
Respons skema: RecommendationResponse (services/judul/models/schemas.py).
Satu berkas JSON mentah per percobaan di gateway/tests/v2/judul-contract/trial-*.json.

Pemakaian (stack sudah hidup):  python gateway/tests/v2/harness/judul_contract_run.py [--pause 2]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import meta  # noqa: E402
from harness.gateway import GatewayClient, mask  # noqa: E402
from harness.results_io import write_trial  # noqa: E402
from harness.safety import AbortMonitor  # noqa: E402

ENDPOINT = "/api/judul-recommender/get-recommendations"
OUT_DIR = Path(__file__).resolve().parent.parent / "judul-contract"
FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "judul-profiles.json"
REPEATS = 5


def validate_schema(body) -> tuple[bool, list[str]]:
    """Validasi manual setara pydantic RecommendationResponse."""
    errs: list[str] = []
    if not isinstance(body, dict):
        return False, ["root bukan objek"]
    recs = body.get("rekomendasi")
    if not isinstance(recs, list):
        return False, ["field 'rekomendasi' tidak ada atau bukan list"]
    for i, r in enumerate(recs):
        if not isinstance(r, dict):
            errs.append(f"[{i}] bukan objek")
            continue
        for f in ("judul", "deskripsi", "metodologi"):
            if not isinstance(r.get(f), str):
                errs.append(f"[{i}].{f} bukan string")
        kw = r.get("keywords", [])
        if not (isinstance(kw, list) and all(isinstance(k, str) for k in kw)):
            errs.append(f"[{i}].keywords bukan list[str]")
        refs = r.get("referensi", [])
        if not isinstance(refs, list):
            errs.append(f"[{i}].referensi bukan list")
        else:
            for j, ref in enumerate(refs):
                if not (isinstance(ref, dict) and isinstance(ref.get("sitasi"), str) and isinstance(ref.get("link"), str)):
                    errs.append(f"[{i}].referensi[{j}] tidak sesuai {{sitasi:str, link:str}}")
    return (not errs), errs


def is_fallback_ref(ref: dict) -> bool:
    return str(ref.get("sitasi", "")).startswith(("Silakan cari paper terkait", "Atau gunakan Semantic Scholar"))


def compose(fmt: str, p: dict) -> str:
    return fmt.format(bidang=p["bidang"], minat=p["minat"], kompetensi=p["kompetensi"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pause", type=float, default=2.0, help="jeda antar permintaan (detik)")
    args = ap.parse_args()

    fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
    profiles = fx["profiles"]
    planned = len(profiles) * REPEATS

    ok, problems = meta.stack_health()
    if not ok:
        print("ABORT: stack belum healthy: " + "; ".join(problems))
        return 2

    run_meta = meta.collect_metadata("judul-contract")
    run_meta["run_started_at"] = meta.now_iso()
    run_meta["planned_trials"] = planned
    run_meta["pause_sec"] = args.pause
    run_meta["token_usage_note"] = "endpoint judul tidak mengembalikan penggunaan token; tidak tersedia"
    print(f"Commit {run_meta['commit_hash'][:7]} | model {run_meta['llm_model']} | {planned} percobaan, jeda {args.pause}s")

    client = GatewayClient()
    try:
        client.register_and_login()
    except RuntimeError as e:
        print("ABORT: " + str(e))
        return 2

    monitor = AbortMonitor()
    abort_reason = None
    executed = 0
    seq = 0
    # Urutan rep-major agar bila berhenti dini data tetap seimbang antar profil.
    for rep in range(1, REPEATS + 1):
        for prof in profiles:
            seq += 1
            refreshed = client.ensure_fresh_token()
            interests = compose(fx["compose_format"], prof)
            started = meta.now_iso()
            resp = client.request("POST", ENDPOINT, {"interests": interests})

            parsed = None
            parse_err = None
            if resp.body:
                try:
                    parsed = resp.json()
                except ValueError as e:
                    parse_err = f"respons bukan JSON: {e}"
            schema_ok, schema_errs = (False, [parse_err or "tidak ada body"])
            n_titles = 0
            has_ref = False
            n_fallback = n_refs = 0
            if resp.status == 200 and parsed is not None:
                schema_ok, schema_errs = validate_schema(parsed)
                recs = parsed.get("rekomendasi", []) if isinstance(parsed, dict) else []
                recs = recs if isinstance(recs, list) else []
                n_titles = len(recs)
                all_refs = [x for r in recs if isinstance(r, dict) for x in (r.get("referensi") or []) if isinstance(x, dict)]
                n_refs = len(all_refs)
                has_ref = n_refs > 0
                n_fallback = sum(1 for x in all_refs if is_fallback_ref(x))

            error_message = None
            if resp.status != 200:
                if resp.error:
                    error_message = resp.error
                else:
                    detail = parsed.get("detail") if isinstance(parsed, dict) else None
                    error_message = mask(str(detail if detail is not None else resp.body), 500)

            is_error = resp.status != 200
            trial = {
                "metadata": {**run_meta, "recorded_at": meta.now_iso()},
                "trial": {
                    "sequence": seq, "profile_id": prof["id"], "repeat": rep, "started_at": started,
                    "token_refreshed_before": refreshed,
                },
                "request": {"method": "POST", "path": ENDPOINT, "body": {"interests": interests}},
                "response": {
                    "http_status": resp.status,
                    "latency_ms": round(resp.latency_ms, 1),
                    "network_error": resp.error,
                    "raw_body": mask(resp.body, 60000),
                },
                "evaluation": {
                    "schema_valid": bool(resp.status == 200 and schema_ok),
                    "schema_errors": schema_errs if (resp.status == 200 and not schema_ok) else [],
                    "n_titles": n_titles,
                    "exactly_3_titles": n_titles == 3,
                    "has_references": has_ref,
                    "n_references": n_refs,
                    "n_fallback_references": n_fallback,
                    "is_5xx": 500 <= resp.status <= 599,
                    "error_message": error_message,
                },
            }
            write_trial(OUT_DIR, f"trial-{prof['id']}-r{rep}", trial)
            executed += 1
            print(f"[{seq:02d}/{planned}] {prof['id']} r{rep}: HTTP {resp.status} {resp.latency_ms:7.0f} ms "
                  f"schema={trial['evaluation']['schema_valid']} judul={n_titles}"
                  + (f" ERR={error_message[:80]}" if error_message else ""))

            reason = monitor.check(is_error, resp.status, resp.body if is_error else "")
            if reason:
                abort_reason = reason
                break
            if seq < planned:
                time.sleep(args.pause)
        if abort_reason:
            break

    run_meta["run_finished_at"] = meta.now_iso()
    run_meta["executed_trials"] = executed
    run_meta["aborted"] = abort_reason is not None
    run_meta["abort_reason"] = abort_reason
    run_meta["login_events"] = client.login_events
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "run-meta.json").write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if abort_reason:
        print(f"\nUJI DIHENTIKAN: {abort_reason} (dijalankan {executed}/{planned}). Laporkan.")
    from harness import judul_contract_summarize
    judul_contract_summarize.main()
    return 1 if abort_reason else 0


if __name__ == "__main__":
    sys.exit(main())

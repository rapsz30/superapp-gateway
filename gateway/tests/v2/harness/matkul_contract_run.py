"""Uji kontrak services/matkul melalui NGINX gateway (/api/matkul-recommender/*).

Mengikuti docs/test-v2/RULES.md:
- Ekstraksi panduan via POST /api/matkul-recommender/panduan/extract-upload (tanpa LLM).
- Rekomendasi via POST /api/matkul-recommender/rekomendasi, 5 repetisi per profil, berurutan.
- Simpan 1 JSON mentah per percobaan, trials.csv, run-meta.json, dan summary.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parent
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from gateway import GatewayClient, mask  # noqa: E402
from meta import collect_metadata, now_iso  # noqa: E402
from safety import AbortMonitor  # noqa: E402
from matkul_contract_summarize import (  # noqa: E402
    build_summary,
    compute_invariants,
    validate_rekomendasi_schema,
)


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

REPO_ROOT = HARNESS_DIR.parents[3]
FIXTURES_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "profiles-parsed.json"
PANDUAN_PDF_PATH = REPO_ROOT / "docs" / "khs-panduan" / "Panduan Key-in Ganjil 26-27.docx (1).pdf"
OUT_DIR = REPO_ROOT / "gateway" / "tests" / "v2" / "matkul-contract"


def upload_panduan_via_gateway(client: GatewayClient, pdf_path: Path) -> tuple[int, float, int, str, str | None]:
    """Unggah PDF panduan ke /api/matkul-recommender/panduan/extract-upload sebagai multipart/form-data."""
    pdf_bytes = pdf_path.read_bytes()
    boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
    filename = pdf_path.name
    header = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file_pdf"; filename="{filename}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8")
    footer = f"\r\n--{boundary}--\r\n".encode("utf-8")
    body = header + pdf_bytes + footer

    req = urllib.request.Request(
        client.base + "/api/matkul-recommender/panduan/extract-upload",
        data=body,
        method="POST",
    )
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    if client._token:
        req.add_header("Authorization", f"Bearer {client._token}")

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=client.timeout) as r:
            raw = r.read().decode("utf-8", errors="replace")
            lat = (time.perf_counter() - t0) * 1000
            data = json.loads(raw)
            return r.status, lat, len(pdf_bytes), str(data.get("text") or ""), None
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        lat = (time.perf_counter() - t0) * 1000
        return e.code, lat, len(pdf_bytes), "", mask(raw, 400)
    except Exception as exc:  # noqa: BLE001
        lat = (time.perf_counter() - t0) * 1000
        return 0, lat, len(pdf_bytes), "", f"{type(exc).__name__}: {mask(str(exc), 300)}"


def build_rekomendasi_payload(profile: dict, panduan_text: str) -> dict:
    m = profile.get("mahasiswa") or {}
    ring = profile.get("ringkasan") or {}
    nilai_rows = [
        {
            "kode": r.get("kode", ""),
            "nama": r.get("nama", ""),
            "sks": r.get("sks", 0),
            "nilai": r.get("nilai", ""),
            "semester": r.get("semester", ""),
        }
        for r in (profile.get("nilai") or [])
    ]
    return {
        "panduan_text": panduan_text,
        "khs": {
            "mahasiswa": {
                "nama": m.get("nama") or "-",
                "nim": m.get("nim") or "-",
                "fakultas": m.get("fakultas") or "-",
                "prodi": m.get("prodi") or "-",
            },
            "nilai": nilai_rows,
            "ringkasan": {
                "total_sks": ring.get("total_sks"),
                "total_mk": ring.get("total_mk"),
                "ipk": ring.get("ipk"),
            },
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Matkul contract test runner")
    parser.add_argument("--reps", type=int, default=5, help="Repetisi per profil")
    parser.add_argument("--pause", type=float, default=2.0, help="Jeda antar percobaan (detik)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    profiles = fixtures.get("profiles") or []
    if not profiles:
        print("ERROR: Tidak ada profil di profiles-parsed.json", file=sys.stderr)
        return 1
    if not PANDUAN_PDF_PATH.exists():
        print(f"ERROR: Panduan PDF tidak ditemukan: {PANDUAN_PDF_PATH}", file=sys.stderr)
        return 1

    meta = collect_metadata(scope="matkul-contract")
    meta["run_started_at"] = now_iso()
    meta["reps_per_profile"] = args.reps
    meta["pause_sec"] = args.pause
    meta["panduan_pdf_path"] = str(PANDUAN_PDF_PATH.relative_to(REPO_ROOT)).replace("\\", "/")

    client = GatewayClient(timeout=120.0)
    client.register_and_login()

    p_status, p_lat_ms, p_bytes, panduan_text, p_err = upload_panduan_via_gateway(client, PANDUAN_PDF_PATH)
    meta["panduan_extract"] = {
        "http_status": p_status,
        "latency_ms": round(p_lat_ms, 2),
        "pdf_file_bytes": p_bytes,
        "extracted_chars": len(panduan_text),
        "error": p_err,
    }
    print(f"[panduan/extract-upload] status={p_status} bytes={p_bytes} chars={len(panduan_text)} lat={p_lat_ms:.1f}ms")
    if p_status != 200 or not panduan_text.strip():
        print(f"ERROR: Ekstraksi panduan gagal: {p_err}", file=sys.stderr)
        write_json(OUT_DIR / "run-meta.json", meta)
        return 1

    monitor = AbortMonitor(window=10, max_error_rate=0.30)
    trials: list[dict] = []
    aborted_reason: str | None = None
    seq = 0

    for profile in profiles:
        pid = profile["profile_id"]
        cat = profile["category"]
        payload = build_rekomendasi_payload(profile, panduan_text)
        req_bytes = len(json.dumps(payload).encode("utf-8"))

        for rep in range(1, args.reps + 1):
            seq += 1
            if time.time() - client.token_obtained_at > max(60.0, client.token_ttl - 120.0):
                client._login()

            t_start = now_iso()
            resp = client.request("POST", "/api/matkul-recommender/rekomendasi", payload=payload, auth=True)

            parsed_body = None
            parse_err = None
            if resp.body:
                try:
                    parsed_body = resp.json()
                except Exception as exc:  # noqa: BLE001
                    parse_err = f"JSONDecodeError: {exc}"

            schema_ok, schema_errors = (False, [parse_err or "empty body"])
            if resp.status == 200 and isinstance(parsed_body, dict):
                schema_ok, schema_errors = validate_rekomendasi_schema(parsed_body)

            inv = compute_invariants(profile, parsed_body if isinstance(parsed_body, dict) else None)
            reks = (parsed_body or {}).get("rekomendasi_semester_depan") if isinstance(parsed_body, dict) else []
            if not isinstance(reks, list):
                reks = []
            n_rek = len(reks)
            n_ulang = sum(1 for x in reks if isinstance(x, dict) and x.get("jenis") == "ulang")
            n_baru = sum(1 for x in reks if isinstance(x, dict) and x.get("jenis") == "baru")

            err_msg = resp.error or parse_err
            if resp.status != 200 and not err_msg:
                err_msg = mask(resp.body, 400)

            trial = {
                "metadata": {
                    **meta,
                    "recorded_at": now_iso(),
                    "sequence": seq,
                },
                "trial": {
                    "profile_id": pid,
                    "category": cat,
                    "repetition": rep,
                    "started_at": t_start,
                    "endpoint": "/api/matkul-recommender/rekomendasi",
                    "request_body_bytes": req_bytes,
                    "panduan_pdf_bytes": p_bytes,
                },
                "response": {
                    "http_status": resp.status,
                    "latency_ms": round(resp.latency_ms, 2),
                    "token_usage": None,
                    "error_message": err_msg,
                    "body": parsed_body if parsed_body is not None else mask(resp.body, 1000),
                },
                "evaluation": {
                    "schema_valid": schema_ok,
                    "schema_errors": schema_errors,
                    "n_recommendations": n_rek,
                    "n_ulang": n_ulang,
                    "n_baru": n_baru,
                    "empty_recommendations": n_rek == 0,
                    "empty_new_recommendations": n_baru == 0,
                    **inv,
                },
            }
            out_file = OUT_DIR / f"trial-{pid}-r{rep:02d}.json"
            write_json(out_file, trial)
            trials.append(trial)

            print(
                f"[{seq}] {pid} r{rep}/{args.reps}: HTTP {resp.status} lat={resp.latency_ms:.0f}ms "
                f"schema={schema_ok} recs={n_rek}(ulang={n_ulang},baru={n_baru}) "
                f"inv_all={inv['all_invariants_pass']}"
            )

            abort_reason = monitor.check(resp.status != 200, resp.status, resp.body or "")
            if abort_reason:
                aborted_reason = abort_reason
                print(f"ABORT: {aborted_reason}", file=sys.stderr)
                break

            if rep < args.reps:
                time.sleep(args.pause)
        if aborted_reason:
            break

    meta["run_finished_at"] = now_iso()
    meta["executed_trials"] = len(trials)
    meta["aborted"] = aborted_reason is not None
    meta["abort_reason"] = aborted_reason
    write_json(OUT_DIR / "run-meta.json", meta)

    # Tulis trials.csv
    csv_path = OUT_DIR / "trials.csv"
    fields = [
        "sequence", "profile_id", "category", "repetition", "http_status", "latency_ms",
        "request_body_bytes", "panduan_pdf_bytes", "schema_valid", "n_recommendations",
        "n_ulang", "n_baru", "empty_recommendations", "empty_new_recommendations",
        "inv_a_no_full_lulus_in_all", "inv_a_strict_no_lulus_in_all", "inv_a_no_passed_in_baru",
        "inv_b_no_repeat_in_baru", "inv_c_no_empty_kode", "inv_d_evaluasi_matches_uii_grade",
        "all_invariants_pass", "token_usage", "error_message", "commit_hash", "recorded_at", "llm_model",
    ]
    llm_str = "; ".join(f"{k}={v}" for k, v in (meta.get("llm_model") or {}).items())
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for t in trials:
            tr = t["trial"]
            rs = t["response"]
            ev = t["evaluation"]
            md = t["metadata"]
            w.writerow({
                "sequence": md["sequence"],
                "profile_id": tr["profile_id"],
                "category": tr["category"],
                "repetition": tr["repetition"],
                "http_status": rs["http_status"],
                "latency_ms": rs["latency_ms"],
                "request_body_bytes": tr["request_body_bytes"],
                "panduan_pdf_bytes": tr["panduan_pdf_bytes"],
                "schema_valid": ev["schema_valid"],
                "n_recommendations": ev["n_recommendations"],
                "n_ulang": ev["n_ulang"],
                "n_baru": ev["n_baru"],
                "empty_recommendations": ev["empty_recommendations"],
                "empty_new_recommendations": ev["empty_new_recommendations"],
                "inv_a_no_full_lulus_in_all": ev["inv_a_no_full_lulus_in_all"],
                "inv_a_strict_no_lulus_in_all": ev["inv_a_strict_no_lulus_in_all"],
                "inv_a_no_passed_in_baru": ev["inv_a_no_passed_in_baru"],
                "inv_b_no_repeat_in_baru": ev["inv_b_no_repeat_in_baru"],
                "inv_c_no_empty_kode": ev["inv_c_no_empty_kode"],
                "inv_d_evaluasi_matches_uii_grade": ev["inv_d_evaluasi_matches_uii_grade"],
                "all_invariants_pass": ev["all_invariants_pass"],
                "token_usage": rs["token_usage"] or "",
                "error_message": rs["error_message"] or "",
                "commit_hash": md["commit_hash"],
                "recorded_at": md["recorded_at"],
                "llm_model": llm_str,
            })

    summary = build_summary(trials, meta)
    write_json(OUT_DIR / "summary.json", summary)
    print(f"Selesai: {len(trials)} percobaan disimpan ke {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Simulasi kegagalan penyedia LLM serentak pada ketiga service (judul, matkul, microcred).

Menggunakan mock-llm container via compose override gateway/tests/fault/docker-compose.mock-llm.yml.
Menjalankan 6 skenario: timeout, http_429, http_500, invalid_json, empty, unreachable.
"""
from __future__ import annotations

import csv
import json
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parents[1] / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from gateway import GatewayClient, mask  # noqa: E402
from meta import collect_metadata, now_iso  # noqa: E402
from microcred_contract_run import build_answers  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]
COMPOSE_BASE = REPO_ROOT / "docker-compose.yml"
COMPOSE_MOCK = REPO_ROOT / "gateway" / "tests" / "fault" / "docker-compose.mock-llm.yml"
OUT_DIR = Path(__file__).resolve().parent
FIXTURES_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "profiles-parsed.json"
MC_PATTERNS_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "microcred-patterns.json"
MOCK_CTRL = "http://127.0.0.1:18080"

SCENARIOS = [
    {"id": "timeout", "desc": "Mock LLM menunggu 130s (> timeout microcred 60s, NGINX judul 60s, NGINX matkul 120s)"},
    {"id": "http_429", "desc": "Mock LLM mengembalikan HTTP 429 Rate Limit"},
    {"id": "http_500", "desc": "Mock LLM mengembalikan HTTP 500 Internal Server Error"},
    {"id": "invalid_json", "desc": "Mock LLM mengembalikan HTTP 200 dengan body bukan JSON valid"},
    {"id": "empty", "desc": "Mock LLM mengembalikan HTTP 200 dengan body kosong"},
    {"id": "unreachable", "desc": "Container mock-llm dihentikan (host tidak terjangkau)"},
]

RAW_TRACE_RE = re.compile(r"(Traceback \(most recent call last\)|File \"/app/|at Object\.|TypeError:|SyntaxError:|ReferenceError:)", re.I)


def run_cmd(args: list[str], timeout: int = 180) -> tuple[int, str]:
    p = subprocess.run(args, cwd=REPO_ROOT, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + "\n" + p.stderr).strip()


def compose_mock_cmd(*subargs: str) -> list[str]:
    return ["docker", "compose", "-f", str(COMPOSE_BASE), "-f", str(COMPOSE_MOCK), *subargs]


def wait_stack_healthy(expect_mock: bool = True, max_sec: int = 180) -> tuple[bool, float]:
    t0 = time.perf_counter()
    expected_min = 10 if expect_mock else 9
    while time.perf_counter() - t0 < max_sec:
        rc, out = run_cmd(["docker", "ps", "-a", "--filter", "label=com.docker.compose.project=superapp", "--format", "{{.Names}}|{{.State}}|{{.Status}}"])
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
    req = urllib.request.Request(f"{MOCK_CTRL}/_control?mode={mode}", method="GET")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def is_readable_error(status: int, body: str) -> bool:
    if status == 0 or not body:
        return False
    if RAW_TRACE_RE.search(body):
        return False
    try:
        obj = json.loads(body)
        if isinstance(obj, dict) and any(k in obj for k in ("detail", "error", "message")):
            return True
    except Exception:
        pass
    return len(body.strip()) > 0 and "<html" not in body.lower()


def test_judul(client: GatewayClient) -> dict:
    r = client.request("POST", "/api/judul-recommender/get-recommendations", {"interests": "machine learning"}, auth=True)
    return {
        "service": "judul",
        "http_status": r.status,
        "latency_ms": round(r.latency_ms, 2),
        "error": r.error,
        "readable_error": is_readable_error(r.status, r.body) if r.status != 200 else None,
        "body_excerpt": mask(r.body, 400),
    }


def test_matkul(client: GatewayClient, profile: dict) -> dict:
    payload = {
        "panduan_text": "Panduan Akademik Informatika UII Semester Ganjil. Mata kuliah lanjutan tersedia sesuai kurikulum.",
        "khs": {
            "mahasiswa": {"nama": "Uji Fault", "nim": "24523999", "fakultas": "FTI", "prodi": "Informatika"},
            "nilai": profile["nilai"][:6],
            "ringkasan": {"total_sks": 20, "total_mk": 6, "ipk": 3.2},
        },
    }
    r = client.request("POST", "/api/matkul-recommender/rekomendasi", payload, auth=True)
    return {
        "service": "matkul",
        "http_status": r.status,
        "latency_ms": round(r.latency_ms, 2),
        "error": r.error,
        "readable_error": is_readable_error(r.status, r.body) if r.status != 200 else None,
        "body_excerpt": mask(r.body, 400),
    }


def test_microcred(mc_pattern: dict, poll_timeout: float = 240.0) -> dict:
    client = GatewayClient(timeout=150.0)
    client.register_and_login()
    t0 = time.perf_counter()
    start = client.request("POST", "/api/micro-cred/assessments/start", {"role_slug": "backend-engineer"}, auth=True)
    if start.status != 200:
        return {
            "service": "microcred",
            "http_status": start.status,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "error": start.error or mask(start.body, 300),
            "degraded": None,
            "essay_score": None,
            "final_status": "start_failed",
        }
    sdata = start.json()
    aid = sdata["assessment_id"]
    answers = build_answers(sdata.get("questions") or [], mc_pattern, random.Random(42))

    sub = client.request("POST", f"/api/micro-cred/assessments/{aid}/submit", {"responses": answers}, auth=True)
    if sub.status != 200:
        return {
            "service": "microcred",
            "assessment_id": aid,
            "http_status": sub.status,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "error": sub.error or mask(sub.body, 300),
            "degraded": None,
            "essay_score": None,
            "final_status": "submit_failed",
        }

    t_sub = time.perf_counter()
    final_status = "timeout"
    degraded_status = None
    while time.perf_counter() - t_sub < poll_timeout:
        st = client.request("GET", f"/api/micro-cred/assessments/{aid}/status", auth=True)
        if st.status == 200:
            sj = st.json()
            final_status = sj.get("status")
            degraded_status = sj.get("degraded")
            if final_status in ("completed", "failed"):
                break
        time.sleep(1.5)

    res = client.request("GET", f"/api/micro-cred/assessments/{aid}/result", auth=True)
    res_j = res.json() if res.status == 200 else {}
    sb = res_j.get("score_breakdown") or {}
    essay_obj = sb.get("essay") or {}
    essay_score = essay_obj.get("score") if isinstance(essay_obj, dict) else essay_obj
    return {
        "service": "microcred",
        "assessment_id": aid,
        "submit_http_status": sub.status,
        "result_http_status": res.status,
        "final_status": final_status,
        "latency_ms": round((time.perf_counter() - t_sub) * 1000, 2),
        "degraded": res_j.get("degraded", degraded_status),
        "rag_degraded": (res_j.get("rag_traces") or {}).get("degraded"),
        "essay_score": essay_score,
        "readable_error": None if final_status == "completed" else is_readable_error(res.status, res.body),
        "body_excerpt": mask(res.body, 400),
    }


def probe_non_llm(client: GatewayClient) -> dict:
    checks = {
        "healthz": client.request("GET", "/healthz", auth=False),
        "microcred_tracks": client.request("GET", "/api/micro-cred/tracks", auth=True),
        "microcred_health": client.request("GET", "/api/micro-cred/health", auth=False),
        "judul_root": client.request("GET", "/api/judul-recommender/", auth=True),
    }
    return {
        k: {"http_status": r.status, "latency_ms": round(r.latency_ms, 2), "ok": r.status == 200}
        for k, r in checks.items()
    }


def measure_recovery(client: GatewayClient, profile: dict, mc_pattern: dict, max_wait: float = 45.0) -> dict:
    results = {}
    for name in ("judul", "matkul", "microcred"):
        t_svc = time.perf_counter()
        ok = False
        last = None
        while time.perf_counter() - t_svc < max_wait:
            if name == "judul":
                last = test_judul(client)
                ok = last["http_status"] == 200
            elif name == "matkul":
                last = test_matkul(client, profile)
                ok = last["http_status"] == 200
            else:
                last = test_microcred(mc_pattern, poll_timeout=45.0)
                ok = last.get("final_status") == "completed" and (last.get("essay_score") or 0) > 0
            if ok:
                break
            time.sleep(1.0)
        results[name] = {
            "recovered": ok,
            "recovery_ms": round((time.perf_counter() - t_svc) * 1000, 2),
            "sample": last,
        }
    return results


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    profile = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))["profiles"][0]
    mc_pattern = json.loads(MC_PATTERNS_PATH.read_text(encoding="utf-8"))["patterns"][0]

    print("1. Menyalakan stack dengan override mock-llm...")
    rc_b, out_b = run_cmd(compose_mock_cmd("build", "mock-llm"), timeout=180)
    if rc_b != 0:
        print(f"ERROR build mock-llm: {out_b}", file=sys.stderr)
        return 1
    rc, out = run_cmd(compose_mock_cmd("up", "-d"), timeout=180)
    if rc != 0:
        print(f"ERROR compose up mock-llm: {out}", file=sys.stderr)
        return 1

    ok, elapsed = wait_stack_healthy(expect_mock=True, max_sec=180)
    print(f"   Stack healthy={ok} ({elapsed}s)")
    if not ok:
        print("ERROR: Stack tidak healthy", file=sys.stderr)
        return 1

    meta = collect_metadata(scope="fault-llm")
    meta["run_started_at"] = now_iso()

    client_j = GatewayClient(timeout=150.0)
    client_m = GatewayClient(timeout=150.0)
    client_c = GatewayClient(timeout=150.0)
    for cl in (client_j, client_m, client_c):
        cl.register_and_login()

    all_results = []
    try:
        for sc in SCENARIOS:
            sid = sc["id"]
            print(f"\n=== Skenario: {sid} ===")
            if sid == "unreachable":
                rc_stop, _ = run_cmd(compose_mock_cmd("stop", "mock-llm"), timeout=60)
                print(f"   mock-llm stopped (rc={rc_stop})")
            else:
                ctrl = set_mock_mode(sid)
                print(f"   mock-llm mode={ctrl}")

            # Jalankan 3 service bersamaan + probe non-LLM di tengah gangguan
            with ThreadPoolExecutor(max_workers=4) as ex:
                fj = ex.submit(test_judul, client_j)
                fm = ex.submit(test_matkul, client_m, profile)
                fc = ex.submit(test_microcred, mc_pattern, 260.0)
                fp = ex.submit(probe_non_llm, client_j)
                res_j = fj.result()
                res_m = fm.result()
                res_c = fc.result()
                res_p = fp.result()

            print(f"   judul: HTTP {res_j['http_status']} ({res_j['latency_ms']}ms) readable={res_j['readable_error']}")
            print(f"   matkul: HTTP {res_m['http_status']} ({res_m['latency_ms']}ms) readable={res_m['readable_error']}")
            print(f"   microcred: status={res_c['final_status']} ({res_c['latency_ms']}ms) degraded={res_c['degraded']} essay={res_c['essay_score']}")
            print(f"   non-LLM probes: { {k: v['http_status'] for k, v in res_p.items()} }")

            # Pulihkan mock-llm & ukur waktu pulih
            t_rec_start = time.perf_counter()
            if sid == "unreachable":
                run_cmd(compose_mock_cmd("start", "mock-llm"), timeout=60)
                wait_stack_healthy(expect_mock=True, max_sec=60)
            set_mock_mode("ok")
            rec = measure_recovery(client_j, profile, mc_pattern, max_wait=45.0)
            total_rec_ms = round((time.perf_counter() - t_rec_start) * 1000, 2)
            print(f"   recovery ({total_rec_ms}ms): judul={rec['judul']['recovered']} matkul={rec['matkul']['recovered']} microcred={rec['microcred']['recovered']}")

            sc_data = {
                "metadata": {**meta, "recorded_at": now_iso()},
                "scenario": sc,
                "services": {"judul": res_j, "matkul": res_m, "microcred": res_c},
                "non_llm_probes": res_p,
                "recovery": {"total_recovery_ms": total_rec_ms, **rec},
            }
            (OUT_DIR / f"scenario-{sid}.json").write_text(json.dumps(sc_data, indent=2, ensure_ascii=False), encoding="utf-8")
            all_results.append(sc_data)
            time.sleep(3.0)
    finally:
        print("\nMemulihkan stack normal (menghapus override mock-llm)...")
        run_cmd(compose_mock_cmd("rm", "-sf", "mock-llm"), timeout=60)
        run_cmd(["docker", "compose", "-f", str(COMPOSE_BASE), "up", "-d"], timeout=180)
        ok_rest, el_rest = wait_stack_healthy(expect_mock=False, max_sec=180)
        print(f"   Stack normal healthy={ok_rest} ({el_rest}s)")

    meta["run_finished_at"] = now_iso()
    summary = {"metadata": meta, "scenarios": all_results}
    (OUT_DIR / "summary-fault-llm.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Tulis CSV ringkasan
    csv_path = OUT_DIR / "fault-llm-results.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "scenario", "judul_status", "judul_ms", "judul_readable",
            "matkul_status", "matkul_ms", "matkul_readable",
            "microcred_status", "microcred_ms", "microcred_degraded", "microcred_essay_score",
            "healthz_status", "tracks_status", "recovery_total_ms",
            "judul_recovered", "matkul_recovered", "microcred_recovered",
        ])
        w.writeheader()
        for s in all_results:
            sv = s["services"]
            np = s["non_llm_probes"]
            rc = s["recovery"]
            w.writerow({
                "scenario": s["scenario"]["id"],
                "judul_status": sv["judul"]["http_status"],
                "judul_ms": sv["judul"]["latency_ms"],
                "judul_readable": sv["judul"]["readable_error"],
                "matkul_status": sv["matkul"]["http_status"],
                "matkul_ms": sv["matkul"]["latency_ms"],
                "matkul_readable": sv["matkul"]["readable_error"],
                "microcred_status": sv["microcred"]["final_status"],
                "microcred_ms": sv["microcred"]["latency_ms"],
                "microcred_degraded": sv["microcred"]["degraded"],
                "microcred_essay_score": sv["microcred"]["essay_score"],
                "healthz_status": np["healthz"]["http_status"],
                "tracks_status": np["microcred_tracks"]["http_status"],
                "recovery_total_ms": rc["total_recovery_ms"],
                "judul_recovered": rc["judul"]["recovered"],
                "matkul_recovered": rc["matkul"]["recovered"],
                "microcred_recovered": rc["microcred"]["recovered"],
            })

    print(f"Selesai! Keluaran disimpan di {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

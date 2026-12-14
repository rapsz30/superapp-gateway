"""Metadata wajib (RULES.md aturan 3): commit hash, tanggal/jam, model LLM, versi image.

Hanya NAMA model yang dibaca dari container (bukan isi .env, bukan API key).
"""
from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]


def _run(args: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(args, cwd=REPO_ROOT, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "").strip()
    except Exception as exc:  # noqa: BLE001
        return 1, f"error: {type(exc).__name__}"


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def git_commit() -> str:
    rc, out = _run(["git", "rev-parse", "HEAD"])
    return out if rc == 0 else "unknown"


def llm_model_names() -> dict[str, str]:
    """Nama model per service, dibaca dari kode/konfigurasi yang berjalan di container."""
    probes = {
        "judul": ["docker", "compose", "exec", "-T", "judul-api", "python", "-c",
                  "from config.settings import settings; print(settings.OPENAI_MODEL)"],
        "matkul": ["docker", "compose", "exec", "-T", "matkul", "node", "-e",
                   "console.log(process.env.OPENAI_MODEL || 'gpt-6-luna')"],
        "microcred": ["docker", "compose", "exec", "-T", "microcred-api", "poetry", "run", "python", "-c",
                      "from src.core.config import get_settings; print(get_settings().openai_model)"],
    }
    result: dict[str, str] = {}
    for svc, cmd in probes.items():
        rc, out = _run(cmd)
        result[svc] = out.splitlines()[-1].strip() if rc == 0 and out else "tidak terbaca"
    return result


def image_versions() -> dict[str, dict[str, str]]:
    rc, out = _run(["docker", "compose", "ps", "-a", "--format",
                    "{{.Service}}|{{.Image}}|{{.ID}}"])
    versions: dict[str, dict[str, str]] = {}
    if rc != 0:
        return versions
    for line in out.splitlines():
        parts = line.split("|")
        if len(parts) < 3:
            continue
        svc, image, cid = parts[0], parts[1], parts[2]
        rc2, img_id = _run(["docker", "inspect", "--format", "{{.Image}}", cid])
        versions[svc] = {"image": image, "image_id": img_id if rc2 == 0 else "unknown"}
    return versions


def stack_health() -> tuple[bool, list[str]]:
    rc, out = _run(["docker", "compose", "ps", "-a", "--format", "{{.Service}}|{{.Status}}"])
    if rc != 0:
        return False, ["docker compose ps gagal"]
    status = {l.split("|")[0]: l.split("|")[1] for l in out.splitlines() if "|" in l}
    expected = ["microcred-api", "microcred-worker", "db", "redis", "judul-api",
                "pocketbase", "matkul", "auth-verifier", "nginx"]
    no_healthcheck = {"microcred-worker"}
    problems = []
    for svc in expected:
        st = status.get(svc)
        if st is None:
            problems.append(f"{svc}: tidak ada")
        elif not st.startswith("Up"):
            problems.append(f"{svc}: {st}")
        elif svc not in no_healthcheck and "(healthy)" not in st:
            problems.append(f"{svc}: {st}")
    return (not problems), problems


def collect_metadata(scope: str) -> dict:
    return {
        "commit_hash": git_commit(),
        "recorded_at": now_iso(),
        "scope": scope,
        "llm_model": llm_model_names(),
        "image_versions": image_versions(),
    }

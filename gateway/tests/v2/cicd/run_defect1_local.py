"""Simulate CI job 'validate' locally on temporary branch test/cicd-defect-1 (NGINX wrong route defect)."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
OUT_DIR = Path(__file__).resolve().parent
HARNESS_DIR = REPO_ROOT / "gateway" / "tests" / "v2" / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from meta import collect_metadata, now_iso  # noqa: E402

NGINX_CONF = REPO_ROOT / "gateway" / "nginx" / "nginx.conf"
BRANCH_NAME = "test/cicd-defect-1"

DEFECT_MARKER = "        # Path lain -> 404 JSON"
DEFECT_SNIPPET = """        # Cacat sengaja uji CI/CD (branch sementara test/cicd-defect-1)
        location /api/cicd-defect-test/ {
            proxy_pass http://service_tidak_ada:9999/;
        }

        # Path lain -> 404 JSON"""


def run_step(name: str, cmd: list[str]) -> dict:
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    dt = round(time.perf_counter() - t0, 3)
    return {
        "step": name,
        "command": " ".join(cmd),
        "returncode": p.returncode,
        "passed": p.returncode == 0,
        "duration_sec": dt,
        "stdout": p.stdout,
        "stderr": p.stderr,
    }


def main() -> int:
    metadata = collect_metadata("cicd-defect-1")
    orig_branch = subprocess.check_output(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(REPO_ROOT), text=True
    ).strip()
    orig_conf = NGINX_CONF.read_text(encoding="utf-8")
    assert DEFECT_MARKER in orig_conf, "Marker line not found in nginx.conf"

    steps_out: list[dict] = []
    started_at = now_iso()
    t_total_0 = time.perf_counter()
    defect_commit = None

    try:
        # Create temporary branch and commit deliberate NGINX route defect
        subprocess.run(["git", "checkout", "-b", BRANCH_NAME], cwd=str(REPO_ROOT), check=True)
        patched_conf = orig_conf.replace(DEFECT_MARKER, DEFECT_SNIPPET, 1)
        NGINX_CONF.write_text(patched_conf, encoding="utf-8")
        subprocess.run(["git", "add", "gateway/nginx/nginx.conf"], cwd=str(REPO_ROOT), check=True)
        subprocess.run(
            ["git", "commit", "-m", "test(cicd): temporary invalid nginx route defect (test/cicd-defect-1)"],
            cwd=str(REPO_ROOT),
            check=True,
        )
        defect_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True
        ).strip()

        # Simulate ci.yml job 'validate' steps verbatim
        steps_out.append(run_step(
            "Validate Docker Compose (gateway-only mode)",
            ["docker", "compose", "-f", "docker-compose.yml", "config", "-q"],
        ))
        steps_out.append(run_step(
            "Validate Docker Compose (debug override mode)",
            ["docker", "compose", "config", "-q"],
        ))
        steps_out.append(run_step(
            "Validate NGINX configuration (nginx -t)",
            [
                "docker", "run", "--rm",
                "-v", f"{NGINX_CONF}:/etc/nginx/nginx.conf:ro",
                "--add-host", "microcred-api:127.0.0.1",
                "--add-host", "judul-api:127.0.0.1",
                "--add-host", "matkul:127.0.0.1",
                "--add-host", "auth-verifier:127.0.0.1",
                "nginx:1.27-alpine", "nginx", "-t",
            ],
        ))
        steps_out.append(run_step(
            "Validate YAML syntax",
            [
                sys.executable, "-c",
                "import pathlib, yaml; "
                "[yaml.safe_load(pathlib.Path(f).read_text(encoding='utf-8')) or print('YAML OK:', f) "
                "for f in ['.github/workflows/ci.yml','.github/workflows/cd.yml','services/microcred/.github/workflows/ci.yml','docker-compose.yml','docker-compose.override.yml']]",
            ],
        ))
    finally:
        # Always restore original nginx.conf if uncommitted, return to original branch, and delete temporary branch
        NGINX_CONF.write_text(orig_conf, encoding="utf-8")
        subprocess.run(["git", "checkout", orig_branch], cwd=str(REPO_ROOT), check=False)
        subprocess.run(["git", "branch", "-D", BRANCH_NAME], cwd=str(REPO_ROOT), check=False)

    total_validate_sec = round(sum(s["duration_sec"] for s in steps_out), 3)
    wall_sec = round(time.perf_counter() - t_total_0, 3)
    failed_steps = [s["step"] for s in steps_out if not s["passed"]]

    result = {
        "metadata": metadata,
        "branch": BRANCH_NAME,
        "base_branch": orig_branch,
        "defect_commit": defect_commit,
        "defect_type": "route NGINX salah (proxy_pass http://service_tidak_ada:9999/ di gateway/nginx/nginx.conf)",
        "execution_mode": "simulasi lokal job validate (.github/workflows/ci.yml) tanpa push/merge/deploy",
        "started_at": started_at,
        "finished_at": now_iso(),
        "pipeline_failed": len(failed_steps) > 0,
        "failed_job": "validate (Validate Compose, NGINX & Workflows)" if failed_steps else None,
        "failed_steps": failed_steps,
        "validate_steps_total_sec": total_validate_sec,
        "wall_clock_including_git_sec": wall_sec,
        "steps": steps_out,
    }
    (OUT_DIR / "defect-1-result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    log_lines = [f"=== Defect 1 Local CI Validation ({BRANCH_NAME} @ {defect_commit}) ==="]
    for s in steps_out:
        log_lines.append(f"\n--- Step: {s['step']} | rc={s['returncode']} | duration={s['duration_sec']}s ---")
        if s["stdout"]:
            log_lines.append("[stdout]\n" + s["stdout"].strip())
        if s["stderr"]:
            log_lines.append("[stderr]\n" + s["stderr"].strip())
    (OUT_DIR / "defect-1-validate.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    print(f"pipeline_failed={result['pipeline_failed']} failed_steps={failed_steps} validate_sec={total_validate_sec}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

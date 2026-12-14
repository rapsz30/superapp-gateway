"""Collect full GitHub Actions workflow run history and logs via gh CLI (Part A)."""

from __future__ import annotations

import json
import statistics
import subprocess
from datetime import datetime
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
REPO = "rapsz30/superapp-gateway"


def parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=True, encoding="utf-8", errors="replace")
    return res.stdout


def main() -> None:
    runs_raw = run_cmd([
        "gh", "run", "list", "--repo", REPO, "--limit", "200",
        "--json", "databaseId,workflowName,name,headBranch,headSha,event,status,conclusion,createdAt,updatedAt,startedAt,url",
    ])
    runs = json.loads(runs_raw)
    (OUT_DIR / "gh-runs-all.json").write_text(json.dumps(runs, indent=2), encoding="utf-8")

    detailed = []
    for r in runs:
        rid = r["databaseId"]
        detail = json.loads(run_cmd([
            "gh", "run", "view", str(rid), "--repo", REPO,
            "--json", "databaseId,workflowName,name,headBranch,headSha,event,status,conclusion,createdAt,updatedAt,startedAt,url,jobs",
        ]))
        created = parse_ts(detail["createdAt"])
        updated = parse_ts(detail["updatedAt"])
        started = parse_ts(detail.get("startedAt") or detail["createdAt"])
        detail["total_duration_sec"] = round((updated - created).total_seconds(), 2)
        detail["active_duration_sec"] = round((updated - started).total_seconds(), 2)
        for j in detail.get("jobs", []):
            if j.get("startedAt") and j.get("completedAt"):
                j["duration_sec"] = round((parse_ts(j["completedAt"]) - parse_ts(j["startedAt"])).total_seconds(), 2)
            else:
                j["duration_sec"] = None
        detailed.append(detail)
        print(
            f"run {rid}: wf={detail['workflowName']} event={detail['event']} branch={detail['headBranch']} "
            f"conc={detail['conclusion']} total={detail['total_duration_sec']}s jobs={len(detail.get('jobs', []))}",
            flush=True,
        )

    (OUT_DIR / "gh-runs-detailed.json").write_text(json.dumps(detailed, indent=2), encoding="utf-8")

    # Save failed log of latest run + check failed steps summary across all runs
    if detailed:
        latest_id = detailed[0]["databaseId"]
        try:
            flog = run_cmd(["gh", "run", "view", str(latest_id), "--repo", REPO, "--log-failed"])
            (OUT_DIR / f"ci-run-{latest_id}-failed.log").write_text(flog, encoding="utf-8")
        except subprocess.CalledProcessError as e:
            (OUT_DIR / f"ci-run-{latest_id}-failed.log").write_text((e.stdout or "") + "\n" + (e.stderr or ""), encoding="utf-8")

    n_total = len(detailed)
    n_success = sum(1 for d in detailed if d.get("conclusion") == "success")
    n_fail = sum(1 for d in detailed if d.get("conclusion") == "failure")
    durations = [d["total_duration_sec"] for d in detailed]

    job_stats: dict[str, list[dict]] = {}
    for d in detailed:
        for j in d.get("jobs", []):
            jname = j["name"]
            if jname.startswith("Build Service Images"):
                jname_group = jname
            else:
                jname_group = jname
            job_stats.setdefault(jname_group, []).append({
                "run_id": d["databaseId"],
                "conclusion": j.get("conclusion"),
                "duration_sec": j.get("duration_sec"),
                "failed_steps": [s["name"] for s in j.get("steps", []) if s.get("conclusion") == "failure"],
            })

    summary = {
        "repo": REPO,
        "total_runs": n_total,
        "success_count": n_success,
        "failure_count": n_fail,
        "success_rate": round(n_success / n_total, 4) if n_total else None,
        "total_duration_sec": {
            "median": round(statistics.median(durations), 2) if durations else None,
            "min": min(durations) if durations else None,
            "max": max(durations) if durations else None,
        },
        "jobs_summary": {
            k: {
                "count": len(v),
                "success": sum(1 for x in v if x["conclusion"] == "success"),
                "failure": sum(1 for x in v if x["conclusion"] == "failure"),
                "skipped": sum(1 for x in v if x["conclusion"] == "skipped"),
                "median_sec": round(statistics.median([x["duration_sec"] for x in v if x["duration_sec"] is not None]), 2)
                if any(x["duration_sec"] is not None for x in v) else None,
                "min_sec": min([x["duration_sec"] for x in v if x["duration_sec"] is not None], default=None),
                "max_sec": max([x["duration_sec"] for x in v if x["duration_sec"] is not None], default=None),
                "failed_steps_seen": sorted({st for x in v for st in x["failed_steps"]}),
            }
            for k, v in job_stats.items()
        },
    }
    (OUT_DIR / "gh-history-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Saved gh-history-summary.json")


if __name__ == "__main__":
    main()

"""Measure an exact completed Actions run with its jobs and the workflow used by that run."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# Elapsed inside executed test/verification steps at Actions' one-second precision.
# Archive every step, including mixed build/test steps in a distinct category.
TEST_STEPS = (
    "Campaign behavior with ", "Browser scripts and interaction checks",
    "Check save compatibility", "Full-duration cross-year campaign execution",
    "Offline journey identity", "Offline source collector tests",
    "Require every execution", "Segmented supply, courier rendezvous",
    "Show the selected scope and execute actual browser controls",
    "Verify the exact candidate and compare WASM with CPU replay",
)
MIXED_STEPS = ("Rust rules and reproducible native/WASM build", "Original battle pixels",
               "Current campaign and source builds", "Pinned self-hosted cloud SDK")


def summarize(run, jobs, workflow, expected):
    if run["head_sha"] != expected or run["status"] != "completed":
        raise ValueError("Expected a completed run on the supplied commit")
    groups = {}
    for job in jobs:
        group = job["name"].split(" / ")[-1].split(" (")[0]
        groups.setdefault(group, []).append(job)
    needs = {}
    for match in re.finditer(r"^  ([\w-]+):\n((?:    [^\n]*\n|\n)*)", workflow, re.M):
        dependency = re.search(r"^    needs: (.*)$", match[2], re.M)
        needs[match[1]] = [] if not dependency else dependency[1].strip("[]").split(", ")
    if groups.keys() - needs.keys():
        raise ValueError("Workflow does not describe every job group")
    start = stamp(run["run_started_at"])
    result = []
    for group, members in groups.items():
        prerequisites = [j for key in needs[group] for j in groups[key] if j["conclusion"] != "skipped"]
        ready = max([start] + [stamp(j["completed_at"]) for j in prerequisites])
        for job in members:
            if job["conclusion"] == "skipped":
                continue
            began, end = stamp(job["started_at"]), stamp(job["completed_at"])
            steps = []
            for step in job["steps"]:
                if step["conclusion"] != "success":
                    continue
                name = step["name"]
                category = "test" if name.startswith(TEST_STEPS) else "mixed" if name.startswith(MIXED_STEPS) else "other"
                steps.append(dict(name=name, category=category, seconds=int((
                    stamp(step["completed_at"]) - stamp(step["started_at"])).total_seconds())))
            result.append(dict(job=job["name"], group=group, conclusion=job["conclusion"],
                               start_after_workflow=int((began-start).total_seconds()),
                               after_dependencies=int((began-ready).total_seconds()),
                               elapsed=int((end-began).total_seconds()), steps=steps))
    last = max((j for g in needs["gate"] for j in groups[g] if j["conclusion"] != "skipped"),
               key=lambda j: j["completed_at"])
    return dict(sha=expected, url=run["html_url"], conclusion=run["conclusion"],
                jobs_by_conclusion=Counter(j["conclusion"] for j in jobs),
                workflow_elapsed=int((stamp(run["updated_at"])-start).total_seconds()),
                successful_job_seconds=sum(r["elapsed"] for r in result if r["conclusion"] == "success"),
                test_step_seconds=sum(s["seconds"] for r in result for s in r["steps"] if s["category"] == "test"),
                mixed_build_test_seconds=sum(s["seconds"] for r in result for s in r["steps"] if s["category"] == "mixed"),
                last_gate_prerequisite=last["name"], jobs=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("run", "jobs", "workflow"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("sha")
    args = parser.parse_args()
    pages = json.loads(args.jobs.read_bytes())
    jobs = [row for page in pages for row in page["jobs"]]
    print(json.dumps(summarize(json.loads(args.run.read_bytes()), jobs, args.workflow.read_text(), args.sha), indent=2))

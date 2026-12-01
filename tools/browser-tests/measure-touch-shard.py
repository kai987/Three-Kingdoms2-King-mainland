"""Time one unmodified full-scope touch shard, varying only the allocation poll interval."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

device = "touch-chromium"
index = "1"
case = "order-confirmation-allocation"
source = Path("tests/browser_ui.spec.mjs")
timing = Path("build/browser-timings/touch-chromium-shard-1.json")
default = "await expect.poll(()=>page.evaluate(()=>view.game.extension.command_books.factions.shu.allocation?.active??null)).toBeNull();"
fast = default.replace(")).toBeNull()", "), {intervals:[100]}).toBeNull()")


def measure(arm, list_only=False):
    assert arm in ("A", "B") and os.environ.get("GITHUB_ACTIONS") == "true"
    original = subprocess.check_output(["git", "show", f"HEAD:{source}"])
    assert source.read_bytes() == original and original.count(default.encode()) == 1
    command = ["node", "tools/browser-tests/run-shard.mjs", device, index]
    if list_only:
        command.append("--list")
    if arm == "B":
        source.write_bytes(original.replace(default.encode(), fast.encode()))
    try:
        if timing.exists() and not list_only:
            timing.unlink()  # Each invocation must produce its own reporter output.
        start = time.monotonic_ns()
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        wall_ms = round((time.monotonic_ns() - start) / 1_000_000)
    finally:
        if arm == "B":
            source.write_bytes(original)
    lines = result.stdout.splitlines()
    selection = json.loads(lines[0])
    expected = selection["cases"]
    assert selection["project"] == device and selection["shard"] == 1
    assert len(set(expected)) == len(expected) == 20 and case in expected
    if list_only:
        result.check_returncode()
        report = json.loads("\n".join(lines[1:]))
        assert not report["errors"] and report["stats"]["expected"] == 0
        print("SHARD_SELECTION", json.dumps(expected))
        return
    if result.returncode or not timing.exists():
        # Playwright's normal failure lines identify the failing cases in the job log.
        print("\n".join(lines[-50:]), flush=True)
    worker_proof = re.findall(r"Running (\d+) tests using (\d+) workers", result.stdout)
    assert worker_proof == [("20", "2")], worker_proof
    data = json.loads(timing.read_bytes())
    assert (data["commit"], data["project"], data["shard"]) == (os.environ["GITHUB_SHA"], device, 1)
    assert Counter(row["id"] for row in data["cases"]) == Counter(expected)
    assert all(row["project"] == device for row in data["cases"])
    first_pass = all(len(row["attempts"]) == 1 and row["attempts"][0]["retry"] == 0
                     and row["attempts"][0]["status"] == "passed" for row in data["cases"])
    target, = [row for row in data["cases"] if row["id"] == case]
    print("TOUCH_SHARD_RESULT", json.dumps(dict(arm=arm, wall_ms=wall_ms, case_ms=target["duration_ms"],
          status=data["status"], first_pass=first_pass, workers=2, cases=len(expected),
          comparison_commit=data["commit"], rows=[(r["id"], r["duration_ms"], r["attempts"])
                                                     for r in data["cases"]])), flush=True)
    result.check_returncode()
    assert data["status"] == "passed" and first_pass


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["A"], ["B"], ["A", "--list"], ["B", "--list"]):
        sys.exit("Expected A or B, optionally followed by --list, with assertions enabled")
    measure(sys.argv[1], "--list" in sys.argv)

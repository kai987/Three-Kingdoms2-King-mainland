"""Run the extra, prespecified capacity and disaster check."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

plan = json.loads(Path("docs/verification/turn32/storage-check.json").read_text())


def launch(job):
    arm, (case, seed) = job
    source = sys.argv[1] if arm == "before" else os.environ.get("TURN32_SOURCE","source")
    env = dict(os.environ, LOCAL_FINANCE=str(int(arm == "tight")), TURN32_STORAGE="1", PYTHONPATH=source)
    cmd = [sys.executable, "-B", "tools/turn32/replay.py", "one",
           str(Path(sys.argv[2])/arm), "observer", case, str(seed)]
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    jobs = [(a,c) for c in plan["cases"] for a in plan["arms"]
            if not (a == "before" and "--trial-only" in sys.argv)]
    with ThreadPoolExecutor(int(sys.argv[3])) as pool:
        sys.exit(int(any(list(pool.map(launch, jobs)))))

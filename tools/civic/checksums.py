"""Hash every archived measurement, source delta and shared input used by the trials."""

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path("docs/verification/civic")
BASE = json.loads((ROOT / "plan.json").read_text())["baseline"]
OUT = ROOT / "SHA256SUMS"
SHARED = """
docs/verification/population-balance/plan.json
docs/verification/population-balance/extended.json
docs/verification/tax-long/plan.json
docs/verification/tax-long/scenarios.txt
docs/verification/map-567/rules.json
tools/population-balance/run.py
tools/population-balance/panel.py
tools/population-balance/report.py
tools/winter-supply/speed.py
game/assets/loading/history/record-183.webp
game/build_web.py
game/build_march_core.py
tests/browser_readiness.mjs
""".split()
for case in Path("docs/verification/tax-long/scenarios.txt").read_text().splitlines():
    sub = "supplements" if case == "279-11" else "campaigns"
    SHARED.append(f"game/data/{sub}/{case}.json")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


if __name__ == "__main__":
    paths = set(map(Path, SHARED))
    for folder in (ROOT, Path("tools/civic")):
        paths.update(
            p
            for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"
        )
    paths.update(
        Path(k)
        for k in subprocess.check_output(
            [
                "git",
                "diff",
                "--diff-filter=AM",
                "--name-only",
                BASE,
                "--",
                "source/remake",
                "game",
                "docs/testing.md",
                "tests",
                "tools/ci/test-groups.json",
            ],
            text=True,
        ).splitlines()
    )
    paths.discard(OUT)
    assert len(list((ROOT / "raw").rglob("*.json.gz"))) == 360
    assert all(p.suffix != ".part" for p in paths)
    OUT.write_text("".join(f"{digest(path)}  {path.as_posix()}\n" for path in sorted(paths)))

"""Recreate earlier checkpoints using the historically verified V3.0.9.2 preparation."""

import argparse
from pathlib import Path
from common import ROOT
from v3086_results import read
from v3092_inputs import prefix

SPEC = read(ROOT / "docs/outbound-return-reserve-v3093/protocol.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("case", choices=[c["name"] for c in SPEC["fixed"]])
    a = parser.parse_args()
    prefix(a.archive, a.out, next(c for c in SPEC["fixed"] if c["name"] == a.case))

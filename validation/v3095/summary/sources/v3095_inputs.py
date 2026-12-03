"""Prepare immutable source saves using the SHA-256 archive inventories."""

import argparse, hashlib, json
from pathlib import Path
from common import to_json
from v3095_run import SPEC


def prepare(out, prior, parent):
    origins = []

    def extract(root, archive_sha, remote, folder, initial, ref):
        manifest = {
            n: h
            for h, n in (
                line.split("  ", 1)
                for line in (root / "SHA256SUMS").read_text().splitlines()
            )
        }
        folder.mkdir(exist_ok=True, parents=True)
        for key, target in [(initial, "opening.json.gz"), (ref, "reference.json")]:
            relative = remote + "/" + key
            path = root / relative
            b = path.read_bytes()
            checksum = hashlib.sha256(b).hexdigest()
            assert checksum == manifest[relative]
            if target == "reference.json":
                to_json(folder / target, json.loads(b)["worlds"])
            else:
                (folder / target).write_bytes(b)
            origins.append(
                dict(
                    case=str(folder.relative_to(out)),
                    file=target,
                    archive=archive_sha,
                    original=relative,
                    sha256=checksum,
                )
            )

    for label, mode in [("experiment", "two"), ("formal", "normal")]:
        extract(
            parent,
            SPEC["parent"],
            f"raw/final/fixed/shi-346/{mode}",
            out / "fixed" / label,
            "turn-92.json.gz",
            "run.json",
        )
    for sc, seed in SPEC["screen"][:4]:
        name = f"{sc}-{seed}"
        root, sha = (
            (parent, SPEC["parent"]) if seed // 1000 == 934 else (prior, SPEC["prior"])
        )
        extract(
            root,
            sha,
            "raw/final/holdouts/" + name,
            out / "screen" / name,
            "opening.json.gz",
            "normal/run.json",
        )
    to_json(out / "input-provenance.json", origins)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("v3093", type=Path)
    p.add_argument("v3094", type=Path)
    a = p.parse_args()
    prepare(a.out, a.v3093, a.v3094)

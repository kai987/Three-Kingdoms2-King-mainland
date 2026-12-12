"""Differential test of the finite generated namespace plus malformed boundaries.

Run from the evidence checkout, including when the runtime candidate was rejected.
"""
from pathlib import Path
import importlib.util
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
BUILDS = json.loads(Path(__file__).with_name("builds.json").read_bytes())["builds"]


def load(arm, folder):
    path = folder / f"officers_{arm}.py"
    path.write_bytes(subprocess.check_output(
        ["git", "show", BUILDS[arm]["commit"] + ":source/remake/officers.py"], cwd=ROOT))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def answers(module, value):
    result = [module.is_generated_ref(value), module.ref_sort_key(value)]
    for fn in (module.parse_officer_ref, module.deserialize_officer_ref):
        try:
            result.append(fn(value))
        except ValueError as exc:
            result.append((ValueError, str(exc)))
    return result


def check(a, b):
    for n in range(1, 1_000_001):
        key = f"clerk-{n:06d}"
        assert a.is_generated_ref(key) is b.is_generated_ref(key) is True
        assert a.ref_sort_key(key) == b.ref_sort_key(key) == (1, n)
    other = [None, True, False, [], {}, 1.0, -1, 0, 1, 255, 1199, 1200, "0", "01", "999",
             "clerk-" + "0" * 1_000_000, b"clerk-000001"]
    for n in [0, 1, 9, 10, 255, 99999, 100000, 999999, 1000000, 1000001, 9999999]:
        for width in range(1, 10):
            for prefix in ["clerk-", "Clerk-", "clerk_", "", "clerk-+", " clerk-", "clerk--"]:
                other.append(prefix + str(n).zfill(width))
    for c in [" ", "\t", "\n", "\0", ".", "+", "１", "٠", "²", "-", "/", "_", "x"]:
        for i in range(14):
            other.append("clerk-000001"[:i] + c + "clerk-000001"[i+1:])
    for value in other:
        assert answers(a, value) == answers(b, value), repr(value)[:60]
    info = b._generated_key.cache_info()
    assert info.currsize <= info.maxsize == 1024
    return dict(canonical=1_000_000, boundary_cases=len(other), cache_max=info.maxsize)


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        print(json.dumps(check(load('A', Path(tmp)), load('B', Path(tmp))), indent=2))

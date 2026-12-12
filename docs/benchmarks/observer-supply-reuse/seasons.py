"""Compare both committed scalar projections, including each cumulative meal."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'source'))
BUILDS = json.loads((HERE/'builds.json').read_text())['builds']


def load(folder, arm, name):
    module_path = folder / f'{arm}_{name}.py'
    module_path.write_bytes(subprocess.check_output([
        'git','show',BUILDS[arm]['commit'] + ':source/remake/' + name + '.py'],cwd=ROOT))
    qualified = 'remake.' + module_path.stem
    spec = importlib.util.spec_from_file_location(qualified, module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[qualified] = module
    spec.loader.exec_module(module)
    return module


def exercise(a, b):
    seed = 460736
    rng = random.Random(seed)
    counts = Counter()
    digest = sha256()
    modes = tuple(sorted(a.rules.MARCH_SUPPLY_PERCENT))
    regions = tuple(sorted(a.ROAD_NORMALS[False]))
    reaches = tuple(sorted(a.RIVER_NORMALS[False]))
    for case in range(1800):
        ordinal = case % 360
        start = rng.choice((0, 1, 9, 10, 19, 20, 30, 179, 350))
        flags = () if case % 7 == 0 else tuple(sorted(
            [(k, True) for k in a.PROFILE_KEYS] + [('exceptional_cold_wave', bool(case%2))]))
        visible, ice, legs = {}, {}, []
        for _ in range(1+rng.randrange(4)):
            parts = []
            for _ in range(1+rng.randrange(3)):
                region = rng.choice(regions)
                mode = rng.choice(modes)
                reach = rng.choice(reaches) if mode.startswith('river_') or mode=='embark' else None
                if reach is not None:
                    ice[reach] = tuple(rng.randrange(4) for _ in range(a.VISIBLE_DAYS))
                pack = tuple(rng.randrange(3) for _ in range(a.VISIBLE_DAYS))
                visible[region] = ((0,)*a.VISIBLE_DAYS, 0) if case%3 == 0 else (pack, rng.randrange(4))
                length = (800 if case%179 == 0 else rng.randrange(1, 44)) * a.travel.QUANTA
                part = a.travel.Part(mode, length, region, reach)
                parts.append((part, length-rng.randrange(900)))
            legs.append((tuple(parts), rng.choice(regions)))
        for conservative in (False, True):
            args = tuple(legs), ordinal, start, flags, visible, ice, conservative
            original, optimized = [], []
            left = a._project(*args, meals=original)
            right = b._project(*args, meals=optimized)
            assert left == right and original == optimized, (case, conservative)
            assert b._project(*args) == left, (case, conservative, 'no profile')
            counts['projections'] += 1
            counts['meal_entries'] += len(original)
            counts['bounded'] += left.bounded
            counts['freeze_exposure'] += bool(left.freeze)
            counts['different_start'] += bool(start)
            counts['year_wrap'] += ordinal+start+left.days >= 360
            digest.update(json.dumps([left,original], separators=(',',':')).encode()+b'\n')
    assert all(counts.values())
    return dict(seed=seed, counts=counts, matched_sha256=digest.hexdigest())


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        versions = []
        for arm in 'AB':
            version = load(Path(tmp), arm, 'winter_forecast')
            version.travel = load(Path(tmp), arm, 'winter_travel')
            versions.append(version)
        print(json.dumps(exercise(*versions), indent=2))

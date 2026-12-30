"""Prepare genuine ordinary/compact campaign inputs and verify downloaded full states."""

import argparse, gzip, hashlib, json
from pathlib import Path
from common import to_json
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3086_results import read


def snapshot(payload, key):
    s = verified_save_content(payload)["state"]
    city = s["cities"][key]
    ext = s["extension"]
    return dict(
        turn=s["turn"],
        rng=s["rng"],
        world=digest(s),
        owner=city["owner"],
        grain=city["grain"],
        gold=city["gold"],
        population=ext["city_development"]["cities"][key]["population"],
        market=ext["grain_market"][key]["stock"],
    )


def make(root, output):
    configs = []
    for lane, mode, start, end in [
        ("formal", "normal", 92, 98),
        ("experiment", "normal", 92, 98),
        ("experiment", "buy", 93, 98),
        ("experiment", "defer", 97, 101),
    ]:
        folder = root / "fixed" / lane
        src = (
            folder / "opening.json.gz"
            if start == 92
            else folder / mode / f"turn-{start}.json.gz"
        )
        configs.append(
            (
                lane + "-" + mode,
                "208-10",
                "cangwu",
                src,
                folder / mode / "run.json",
                end,
            )
        )
    replay_dir = root / "attribution"
    if replay_dir.exists():
        for p in sorted(replay_dir.glob("*/metadata.json")):
            info = read(p)
            file = root / info["checkpoint"]
            configs.append(
                (
                    p.parent.name,
                    info["scenario"],
                    info["city"],
                    file,
                    p.parent / "normal/run.json",
                    info["turn"] + 2,
                )
            )
    samples = []
    for i, (name, scenario, key, src, ref, end) in enumerate(configs):
        g = engine(scenario)
        g.load_save(read(src), 0)
        original = g.export_save(compact=bool(i % 2))
        path = output / name
        path.mkdir(exist_ok=True, parents=True)
        file = path / "before.json.gz"
        file.write_bytes(
            gzip.compress(
                json.dumps(
                    original, ensure_ascii=False, separators=(",", ":")
                ).encode(),
                mtime=0,
            )
        )
        g.load_save(read(file), g.revision)
        expected = [snapshot(read(file), key)]
        worlds = {r["turn"]: r for r in read(ref)["worlds"]}
        while g.state.turn < end:
            g.command("observe_turn", {}, g.revision)
            saved = g.export_save(compact=True)
            e = snapshot(saved, key)
            r = worlds[g.state.turn]
            assert (e["world"], e["rng"]) == (r["world"], r["rng"])
            g.load_save(saved, g.revision)
            expected.append(e)
        samples.append(
            dict(
                name=name,
                populationCity=key,
                input_version=original["version"],
                expected=expected,
            )
        )
    to_json(output / "samples.json", samples)


def verify(suite, out):
    cases = read(suite / "samples.json")
    checks = read(out / "checks.json")
    assert len(cases) == len(checks) >= 4 and {x["input_version"] for x in cases} == {
        2,
        3,
    }
    states = []
    for c, r in zip(cases, checks):
        assert c["name"] == r["name"] and not r["errors"]
        for e in c["expected"][1:]:
            p = out / f"{c['name']}-{e['turn']}.json"
            result = snapshot(read(p), c["populationCity"])
            assert e == result
            states.append(
                dict(
                    case=c["name"],
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                    **result,
                )
            )
    to_json(out / "native-readback.json", states)
    print(
        "Verified", len(states), "complete downloaded states in", len(cases), "windows"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["make", "verify"])
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    (make if a.action == "make" else verify)(a.source, a.out)

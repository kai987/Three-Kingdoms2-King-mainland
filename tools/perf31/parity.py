"""Extra control: replay the first three turns of every opening without the AI trial.

Runs concurrently with the economy panel, so these are parity checks, not timings.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path("docs/verification/perf31")
plan = json.loads((ROOT / "plan.json").read_text())
cases = Path(plan['scenarioList']).read_text().splitlines()
seed = plan['speed']['seed']


def one(case):
    from remake.session import CampaignSession
    prior = json.loads(Path(plan["optionsFrom"]).read_text())
    opts = (json.loads(Path(prior["rules"]).read_text())
            | json.loads(Path(prior["options"]).read_text())["options"]
            | prior["override"] | plan["override"] | dict(seed=seed))
    folder = "supplements" if case == "279-11" else "campaigns"
    session = CampaignSession([Path("game/data") / folder / (case + ".json")], record_journal=False)
    session.command("new", opts, 0)
    saved = session.export_save(compact=True)
    session.load_save(saved, session.revision)
    assert session.export_save(compact=True) == saved
    series = []
    for _ in range(3):
        view = session.command("observe_turn", {}, session.revision)
        saved = session.export_save(compact=True)
        series.append(dict(turn=session.game.state.turn,
                           view=sha256(json.dumps(view,separators=(',',':')).encode()).hexdigest(),
                           save=sha256(json.dumps(saved,sort_keys=True,separators=(',',':')).encode()).hexdigest()))
    return series


def check(data):
    assert len(cases)==30 and set(data)==set(cases)
    for case in cases:
        before,after = data[case]["base"],data[case]["optimized"]
        assert before==after and [r["turn"] for r in before]==[2,3,4], case
    print(f"seed {seed}: {len(data)} openings, 90 identical view and save pairs")


if __name__ == "__main__":
    mode, name = sys.argv[1:]
    if mode == "one":
        print(json.dumps(one(name)))
    elif mode == "verify":
        check(json.loads(Path(name).read_text()))
    else:
        rows = {}
        for i,case in enumerate(cases):
            rows[case] = {}
            arms = [("base",mode),("optimized","source")]
            for arm,src in arms[::1 if i%2 else -1]:
                env=dict(os.environ,PYTHONPATH=src,PYTHONHASHSEED="0",MARCH_CORE_BACKEND="rust")
                command=[sys.executable,"-B",__file__,"one",case]
                rows[case][arm]=json.loads(subprocess.check_output(command,env=env))
            Path(name).write_text(json.dumps(rows, indent=2)+"\n")
            print(case,rows[case]["base"]==rows[case]["optimized"],flush=True)
        check(rows)

"""Two fixed-denominator game simulations, independent of annual forecasts."""
import json
from pathlib import Path
from types import SimpleNamespace

from remake import households as h

plan = json.loads(Path("docs/verification/kin48/plan.json").read_text())["pregnancy"]["sample"]
first, last = plan["seeds"]
size = last - first + 1
start = plan["start"]
year = start // 12
people = {1: SimpleNamespace(alive=True, birth_year=year-35), 2: SimpleNamespace(alive=True)}
game = SimpleNamespace(person_definition=lambda state, key: people[key])
social = {"edges": {"1|2": {"value": plan["scores"]}}}
state = SimpleNamespace(officers=people, extension={
    "civil_staff": {"people": {}}, h.FIELD: {"children": {}, "social": social}
})
print("age,trials,base_pct,conceptions,observed_pct,total_loss_pct,losses,observed_loss_pct")
for age in plan["ages"]:
    people[2].birth_year = year - age
    row = {"parents": [1, 2]}
    pregnancy = dict(row, due=start+h.INTERVAL)
    conceived = losses = 0
    for state.seed in range(first, last+1):
        h._conceive(game, state, row, start)
        conceived += row.pop("due", None) is not None
        losses += h._miscarried(game, state, pregnancy)
    pct = h.conception_rate(age) / 10
    risk = h.loss_rate(age) / 100
    actual, observed = 100 * conceived / size, 100 * losses / size
    print(age, size, pct, conceived, actual, risk, losses, observed, sep=",", flush=True)
    assert max(abs(actual-pct), abs(observed-risk)) <= plan["absolute_percentage_point_limit"]

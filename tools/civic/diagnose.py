"""Inspect residual local gaps in the first 184 trial without changing any order."""

import csv
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from remake import city_revenue, strategic_granary
from remake import civic_affairs as civic

from tools.civic import run


def main(dst, case, seed):
    run.configure("civic")
    original = civic.bridge
    rows = []

    def record(state, accounts, bills):
        original(state, accounts, bills)
        for key, due in bills.items():
            city = state.cities[key]
            row = accounts[key]
            gap = due["gold"] - city.gold - row["stipend"].get("gold", 0) - row["settlement"]["covered"]
            if gap <= 0:
                continue
            other = [c for c in state.cities.values() if c.id != key and c.owner == city.owner]
            # Diagnostic upper bound only. No assumed transit, no movement of funds.
            surplus = sum(max(0, c.gold - 4 * bills.get(c.id, {}).get("gold", 0)) for c in other)
            data = state.extension[city_revenue.FIELD]["cities"][key]
            rows.append(
                dict(
                    turn=state.turn,
                    city=key,
                    owner=city.owner,
                    otherHoldings=len(other),
                    gap=gap,
                    due=due["gold"],
                    otherCashAboveFourPays=surplus,
                    outstanding=state.extension[civic.FIELD]["loans"].get(key, 0),
                    previousTax=data["previous"].get("gold", 0),
                    freeGrain=strategic_granary.available(state, city),
                    hungry=row["hungry"],
                    marketDebt=row["flow"]["due"],
                )
            )

    civic.bridge = record
    assert run.engine.run(dst, case, int(seed), 24) == 0
    path = Path(str(seed)) / "24" / (case + ".json.gz")
    with gzip.open(dst / path) as replay, gzip.open(run.ROOT / "raw" / "civic" / "observer" / path) as first:
        assert json.load(replay) == json.load(first)
    with (dst / "local.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]), "184-02", 18402)

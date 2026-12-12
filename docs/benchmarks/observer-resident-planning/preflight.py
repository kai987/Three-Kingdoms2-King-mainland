"""Role of the original dense forest. Run against control A only, outside browser timing."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from remake.campaign import Campaign, Catalog
from remake import travel


class Headless(Campaign):
    def view(self):
        return {}


def measure(path):
    totals = {}
    original = travel.TravelCampaign._native_supply_quotes

    def count(self, trees, *args):
        key = trees.setdefault('probe_id',len(totals))
        counts = totals.setdefault(key, Counter())
        counts['calls'] += 1
        answers = original(self,trees,*args)
        _, _, _, parents, quotes = trees['forest']
        counts['priced_origins'] = len(parents)
        counts['distinct_reachable_pairs'] = len({(s,t) for s,t,_ in quotes})
        counts['origins_with_quotes'] = len({s for s,_,_ in quotes})
        return answers

    raw = path.read_bytes()
    src = json.loads(raw)
    name = src['scenario'].removeprefix('mainland')
    game = Headless(Catalog(Path('game/data/campaigns')/(name+'.json')),record_journal=False)
    game.load_save(src,0)
    travel.TravelCampaign._native_supply_quotes = count
    try:
        game.command('observe_turn',{},game.revision)
    finally:
        travel.TravelCampaign._native_supply_quotes = original
    return dict(input=sha256(raw).hexdigest(),turn=game.state.turn-1,
                graphs=len(totals),counts=sum(totals.values(),Counter()))


if __name__ == '__main__':
    print(json.dumps([measure(Path(p)) for p in sys.argv[1:]],indent=2))

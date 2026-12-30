"""Verify opening visibility, one-shot gates and independently computed costs."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'source'))
from remake import canals, historical_campaigns, public_works, works_catalog, world_campaign
from remake.campaign import Campaign, Catalog
from remake.march_core import using_backend

DATA = ROOT/'game/data'
REPORT = ROOT/'docs/verification/works2/receipt.json'


class Headless(Campaign):
    def view(self):
        return self.revision


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(catalog):
    game = Headless(catalog)
    game.command('new', dict(seed=2026, faction='observer'), 0)
    state = game.state
    before = game.export_save()['checksum']
    rows = public_works.view(game, state)
    assert rows == public_works.view(game, state)
    assert before == game.export_save()['checksum']
    today = (state.year, state.month)
    historical = catalog.data['main_scenario']['group'] != 'if'
    plans = works_catalog.PLANS
    visible = {k for k, w in plans.items() if historical and w.city in state.cities}
    assert {r['key'] for r in rows} == visible
    missing = [k for k, w in plans.items() if historical and w.city not in state.cities]
    assert not missing, missing
    ready = [r['key'] for r in rows if r['phase'] == 'ready']
    assert set(ready) == {k for k in visible if plans[k].date <= today}
    scheduled = [k for k, w in works_catalog.EVENTS.items() if historical and w.date == today]
    events = [r['kind'] for r in state.extension['events']['items'] if r['kind'] in works_catalog.EVENTS]
    assert events == scheduled and not public_works.records(state)
    return dict(cities=len(state.cities), ready=len(ready), future=len(rows)-len(ready),
                awaiting_city=missing, announcements=events, unchanged=before)


def verify():
    banners = json.loads((REPORT.parent/'banners.json').read_text())
    assert len(banners) == len({r['sha256'] for r in banners}) == 40
    assert {r['key'] for r in banners} == works_catalog.PLANS.keys()
    for row in banners:
        assert row['out'] == 'game/assets/event-scenes/works-'+row['key']+'.webp'
        assert sha(ROOT/row['out']) == row['sha256']
        assert sha(ROOT/row['file']) == row['original']
        x, y, w, h = row['crop']
        assert w == 3*h and 0 <= x <= row['w']-w and 0 <= y <= row['h']-h
    previews = sorted((ROOT/'game/assets/loading/chapters').glob('*.webp'))
    assert len(previews) == len({sha(p) for p in previews}) == 30
    assert all((p.parent.parent/'history'/p.name).is_file() for p in previews)
    prices = []
    for k,w in works_catalog.PLANS.items():
        # Independent fixed-price reconstruction, without the runtime price table.
        shifts = w.crew*w.months*3
        grain = (shifts+19)//20
        fee = (w.crew*w.months+99)//100
        gold = fee + 17*w.timber + 21*w.iron + 12*w.tools
        assert (w.shifts, w.grain, w.fee, public_works.budget(w, {})) == (shifts, grain, fee, gold)
        prices.append([k,w.city,w.date,w.crew,w.months,w.timber,w.iron,w.tools,fee,gold,grain])
    assert (len(prices),len(works_catalog.EVENTS),len(canals.WORKS)) == (40,28,14)
    for k,w in works_catalog.EVENTS.items():
        assert historical_campaigns.RULES[k] == (w.date,w.date,(),())
        assert historical_campaigns.EVENT_CITIES[k] == (w.city,)
    pack = None
    results = {}
    for index in ('campaigns/index.json','supplements/index.json'):
        for name in json.loads((DATA/index).read_bytes())['catalogs']:
            base = Catalog(DATA/name, playable=True)
            if not pack:
                pack = world_campaign.additions(base.data)
            small = inspect(base)
            full = inspect(world_campaign.expand(base, pack))
            assert small['ready'] == full['ready'] and small['future'] == full['future']
            results[name] = dict(sha256=sha(DATA/name), group=base.data['main_scenario']['group'],
                                 core=small, world=full)
    assert len(results) == 30 and sum(d['group']=='if' for d in results.values()) == 6
    paths = [Path(__file__).resolve(), ROOT/'tools/historical-works/smoke.mjs',
             ROOT/'tests/test_remake_public_works.py',
             ROOT/'source/remake/works_catalog.py', ROOT/'source/remake/public_works.py',
             ROOT/'source/remake/canals.py']
    paths.extend([REPORT.parent/'plan.json', REPORT.parent/'prompts.json', REPORT.parent/'banners.json',
                  ROOT/'tools/historical-works/banners.mjs', ROOT/'tools/historical-works/chapters.sh',
                  *previews, *(p.parent.parent/'history'/p.name for p in previews)])
    return dict(baseline='add8b20b36cab4ba3a841ac4fe1ca9506d09628f', seed=2026,
                inputs={str(p.relative_to(ROOT)):sha(p) for p in paths},
                columns='id city date crew months timber iron tools fee gold grain'.split(),
                estimates=prices, samples=results)


if __name__ == '__main__':
    with using_backend('python'):
        evidence = json.dumps(verify(), ensure_ascii=False, indent=2)+'\n'
    if '--write' in sys.argv:
        REPORT.write_text(evidence)
    elif REPORT.read_text() != evidence:
        raise SystemExit('Public works evidence differs from the recorded inputs or output')
    print('30 openings x 2 extents, 28 dated proposals and 40 budgets verified')

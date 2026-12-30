"""Replay opening comparisons and actual observer turns. Run from the repository root."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, 'source')
from remake import city_development, city_economy, disaster_costs, farmland, road_disasters, terrain_march
from remake.campaign import Campaign, Catalog
from remake.diannong import SEATS
from remake.map_presentation import city_names
from remake.session import CampaignSession

ROOT = Path('game/data')
RULES = Path('docs/verification/map-567/rules.json')
REPORT = Path('docs/verification/diannong')
EXTRA = dict(seed=2026, faction='observer', agriculture=5, industry=8, cattle_freight=True,
             terrain_march=True, farmland=True, food=3, city_revenue=1, taxation=5, fiscal_balance=4,
             grain_delivery=2, operational_rules=24, disaster_cost_version=1, full_world=True)
# First turn following each administrative change, including the month after the decision.
RUNS = [('campaigns/196-06.json', 13, 'yingchuan', 'office'),
        ('campaigns/227-02.json', 250, 'piling', 'city_founded'),
        ('campaigns/263-05.json', 25, 'xiangcheng', 'city_founded'),
        ('supplements/279-11.json', 43, 'piling', 'city_renamed')]


class Silent(Campaign):
    def view(self):
        return self.revision


def checksum(file):
    return sha256(Path(file).read_bytes()).hexdigest()


def calendar(file, turns, key, event):
    session = CampaignSession([ROOT/file])
    game = Silent(session.surveyed_catalog(session.world_catalog(session.game.catalog)), record_journal=False)
    options = json.loads(RULES.read_bytes()) | EXTRA
    game.command('new', options, 0)
    hits = []
    for _ in range(turns):
        game.command('observe_turn', {}, game.revision)
        state = game.state
        if state.day == 1:
            if event == 'office':
                found = [s for s in state.log if s.startswith('196年10月上旬') and '襄城典農中郎將' in s]
            else:
                found = [r for r in state.extension['events']['items']
                         if r['kind'] == event and r['city_ids'][0] == key
                         and (r['year'], r['month']) == (state.year, state.month)]
            hits.extend([[state.year, state.month]] * len(found))
    assert hits == [dict(office=[196,10], city_founded=[SEATS.get(key, (None, 0))[1],1],
                         city_renamed=[281,1])[event]], hits
    assert (key in state.cities) and (event != 'office' or 'xiangcheng' not in state.cities)
    save = game.export_save(compact=True)
    session.load_save(save, 0)
    assert session.export_save(compact=True) == save
    return dict(turns=turns, target=key, kind=event, hits=hits, checksum=save['checksum'],
                owner=state.cities[key].owner, label=city_names(game.catalog, state.year, state.month)[key])


def totals(catalog):
    resources, troops = catalog.opening_garrisons
    tally = {k:sum(r[k] for r in resources.values()) for k in ('gold', 'grain', 'reserves')}
    tally['soldiers'] = sum(troops.values())
    tally['population'] = sum(city_development.opening_view(catalog, k, seed=2026)['population'] for k in resources)
    return tally


def inspect(file):
    path = ROOT/file
    before = Catalog(path, playable=True, previous_seats=True)
    session = CampaignSession([path])
    base = session.game.catalog
    data = base.data
    year, month = data['start_year'], data['start_month']
    history = data['main_scenario']['group'] != 'if'
    assert history == bool(data.get('diannong_seats'))
    if not history:
        assert data == before.data and base.sha256 == before.sha256
    active = {k for k, (_, start, *_) in SEATS.items() if year >= start and history}
    assert set(data['active_cities']) == set(before.data['active_cities']) | active
    result = dict(sha256=checksum(path), historical=history, added=sorted(active))
    for full in (False, True):
        old, new = [session.surveyed_catalog(session.world_catalog(c) if full else c) for c in (before, base)]
        prior = totals(old)
        assert prior == totals(new), (file, full, prior, totals(new))
        game = Silent(new, record_journal=False)
        opts = dict(seed=2026, faction='observer', agriculture=5, farmland=True, terrain_march=True,
                    cattle_freight=True, full_world=full)
        game.command('new', opts, 0)
        state = game.state
        assert set(state.cities) == set(new.active_city_ids(year,month))
        assert session._save_catalog(base,old.sha256).sha256 == old.sha256
        for k in active:
            parent = SEATS[k][0]
            assert state.cities[k].owner == state.cities[parent].owner
            assert disaster_costs.district_cells(new.data,k,state)>0 and farmland.district(game,k).capacity>0
            for field in ('gold','grain','reserves'):
                assert sum(city_economy.income_at(new.data, x,year,month)[field] for x in (k,parent)) == (
                    city_economy.income_at(old.data,parent,year,month)[field])
            edge = next(r for r in new.data['travel_routes'] if r['to']==k and r['from']==parent)
            assert road_disasters.catalog_index(new).sections[edge['id']]
            assert terrain_march.price(new.data, edge, edge, month, terrain_march.STANDARD)['days']>0
        result['world' if full else 'core'] = dict(totals=prior, previous=old.sha256, current=new.sha256,
                                                    cities=len(state.cities))
    return result


def output(file, result):
    text = json.dumps(result, ensure_ascii=False, indent=2)+'\n'
    if '--write' in sys.argv:
        file.write_text(text)
    else:
        assert file.read_text()==text, file


if __name__ == '__main__':
    if '--turns' in sys.argv:
        results = {}
        for run in RUNS:
            results[run[0]] = calendar(*run)
            print(run[0], results[run[0]], flush=True)
        output(REPORT/'turns.json',dict(rules=checksum(RULES),options=EXTRA,samples=results))
    else:
        files = [file for group in ('campaigns','supplements')
                 for file in json.loads((ROOT/group/'index.json').read_bytes())['catalogs']]
        results = {file:inspect(file) for file in files}
        assert len(results)==30 and sum(r['historical'] for r in results.values())==24
        inputs = [Path('tools/diannong')/p for p in ('derive.py','verify.py','smoke.mjs')]
        inputs += [Path('source/remake')/p for p in ('diannong.py','diannong_data.py')]
        inputs += [Path('tests')/p for p in ('test_remake_diannong.py','test_remake_map_diannong.cjs')]
        inputs += [REPORT/'survey.json']
        output(REPORT/'openings.json', dict(baseline='cab12afb01840319d17a83439abe0fa2eb29ca3a',
             inputs={str(p):checksum(p) for p in inputs},seed=2026,samples=results))
        print('30 core + 30 world openings passed')

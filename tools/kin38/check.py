"""Run the web client's new game payload against every native scenario, then reload it."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
from remake.session import CampaignSession

work = Path('build/kin38')


def verify(session, v, options):
    data, game = session.game.catalog.data, v['game']
    ext = game['extension']
    assert data['historical_women'] and data['historic_roads']
    assert ext['terrain_march'] and ext['farmland'] and 'han_autonomy' in ext
    assert ext['battle_rules_version'] == 536
    assert ext['households']['social']['version'] and ext['agriculture']['freight']['version']
    assert ext['agriculture']['mode'] == 5 and ext['strategy_council']['industry']['stage'] == 8
    assert ext['public_granary']['version'] == 2 and ext['public_granary']['rotation']['version']
    assert ext['city_revenue']['version'] == 1 and ext['civic_affairs']['version'] == 4
    assert ext['food']['stage'] == 3 and ext['taxation']['stage'] == 5
    assert ext['fiscal_balance'] == 4 and ext['grain_delivery'] == 2
    ops = ext['operational_rules']
    assert ops['stage'] == 24 and ops['support'] and ops['winter_supply']
    assert ext['road_disasters']['version'] == options['disaster_rules_version']
    for k, value in options.items():
        if k.endswith('_version') and k not in ('public_granary_version','disaster_rules_version','disaster_cost_version'):
            assert ext[k] == value, k


def sample(task):
    path, full, rules = task
    s = CampaignSession([path], record_journal=False)
    options = dict(rules, faction='observer', seed=18402, difficulty='normal', lifespan='historical')
    v = s.command('new', options, 0)
    verify(s, v, options)
    saved = s.export_save(compact=True)
    v = s.load_save(saved, s.revision)
    verify(s, v, options)
    assert s.export_save(compact=True) == saved
    library = [{k:p[k] for k in ('id','person_id','name')} for p in v['catalog']['library']]
    officers = {k:o['person_id'] for k,o in v['game']['officers'].items()}
    first = v['game']['month']
    for _ in range(3):
        v = s.command('observe_turn', {}, s.revision)
    verify(s, v, options)
    assert v['game']['month'] != first and v['game']['turn'] == 4
    return dict(scenario=path.stem, full=full, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                library=library, officers=officers, turn=v['game']['turn'], month=v['game']['month'])


def main():
    work.mkdir(parents=True,exist_ok=True)
    rules = subprocess.check_output(['node','tools/kin38/rules.cjs'])
    (work/'rules.json').write_bytes(rules)
    paths = sorted(Path('game/data/campaigns').glob('*-*.json'))+[Path('game/data/supplements/279-11.json')]
    assert len(paths) == 30
    tasks = [(p,bool(i),r) for p in paths for i,r in enumerate(json.loads(rules))]
    with ProcessPoolExecutor(3) as workers, (work/'inputs.jsonl').open('w') as out:
        for row in workers.map(sample,tasks):
            print(json.dumps(row, ensure_ascii=False, separators=(',',':')),file=out,flush=True)
            print(row['scenario'],row['full'],row['turn'],len(row['officers']),flush=True)


if __name__ == '__main__':
    main()

"""Extra same-rule late window. Create once with the unmodified engine, then reload on both."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from time import perf_counter_ns, process_time_ns

benchmark = runpy.run_path('tools/trade34/speed.py')
config = dict(benchmark['p'], case='209-06', seed=18402)
start = 102 - config['warmup']


def measure(path, create=False):
    from remake.session import CampaignSession
    from remake import strategic_ai, faction_economy
    p = runpy.run_path('tools/perf31/speed.py')
    base = p['bench']['BASE']
    options = (json.loads(Path(base['rules']).read_text()) |
               json.loads(Path(base['options']).read_text())['options'] | base['override'] |
               p['PLAN']['override'] | benchmark['plan']['override'] |
               dict(seed=config['seed'], operational_rules=config['stage'], realm_support=True,
                    winter_supply=True, adaptive_payroll=True))
    session = CampaignSession([Path('game/data/campaigns/209-06.json')],record_journal=False)
    session.command('new',options,0)
    if create:
        game = session.game
        game.view = lambda: {}
        for _ in range(start):
            game.command('observe_turn',{},game.revision)
        del game.view
        blob = json.dumps(session.export_save(compact=True), separators=(',',':')).encode()
        path.write_bytes(gzip.compress(blob,mtime=0))
        print(start,game.state.turn,sha256(blob).hexdigest())
        return
    saved = json.loads(gzip.decompress(path.read_bytes()))
    session.load_save(saved,session.revision)
    assert saved == session.export_save(compact=True)
    series = []
    def count(original, field):
        def counted(*args, **kw):
            row[field] += 1
            return original(*args, **kw)
        return counted
    run = strategic_ai.run
    def timed(*args, **kw):
        before = process_time_ns()
        result = run(*args, **kw)
        row['aiNs'] = process_time_ns()-before
        return result
    strategic_ai.run = timed
    faction_economy.plan = count(faction_economy.plan, 'plans')
    faction_economy._forecast = count(faction_economy._forecast, 'forecasts')
    for _ in range(config['warmup']+config['turns']):
        turn = session.game.state.turn
        row = dict(turn=turn+1, plans=0, forecasts=0)
        wall, cpu = perf_counter_ns(), process_time_ns()
        view = session.command('observe_turn',{},session.revision)
        after = process_time_ns()
        blob = json.dumps(session.export_save(compact=True),sort_keys=True,separators=(',',':')).encode()
        response = json.dumps(view,separators=(',',':')).encode()
        row.update(cpuNs=process_time_ns()-cpu, commandNs=after-cpu, wallNs=perf_counter_ns()-wall,
                   view=sha256(response).hexdigest(), save=sha256(blob).hexdigest())
        assert session.game.state.turn == turn+1 and view and blob and row['aiNs']
        series.append(row)
    print(json.dumps(series))


if __name__ == '__main__':
    cmd, directory = sys.argv[1], Path(sys.argv[2])
    if cmd in ('create','one'):
        measure(directory/'turn99.json.gz', cmd=='create')
    else:
        data = dict(base=[],candidate=[])
        for i in range(config['repeat']):
            for arm in list(data)[:: -1 if i%2 else 1]:
                env = dict(os.environ, PYTHONPATH=cmd if arm=='base' else 'source',
                           MARCH_CORE_BACKEND='rust',PYTHONHASHSEED='0')
                result = subprocess.check_output([sys.executable,'-B',__file__,'one',directory], env=env)
                data[arm].append(json.loads(result))
                (directory/'speed-late.json').write_text(json.dumps(data,indent=2)+'\n')
                print(i,arm,flush=True)
        print(benchmark['compare'](data))

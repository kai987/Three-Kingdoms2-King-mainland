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

def measure(directory, checkpoint):
    from remake.session import CampaignSession
    from remake.campaign import digest
    from remake import strategic_ai, faction_economy
    options=json.loads((directory/'options.json').read_text())[1]
    options.update(faction='observer',difficulty='normal',lifespan='historical',seed=config['seed'])
    session = CampaignSession([Path('game/data/campaigns/209-06.json')],record_journal=False)
    session.command('new',options,0)
    saved = session.game.export_save()
    saved.pop('checksum')
    saved['state'] = json.load(gzip.open(directory/'control'/f'turn{checkpoint}.json.gz'))
    saved['checksum'] = digest(saved)
    session.game.load_save(saved,session.revision)
    assert session.game.export_save() == saved
    assert session.game.state.turn == int(checkpoint) + 1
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
    cmd, directory, checkpoint = sys.argv[1:]
    directory = Path(directory)
    if cmd == 'one':
        measure(directory,checkpoint)
    else:
        data = dict(base=[],candidate=[])
        for i in range(config['repeat']):
            for arm in list(data)[:: -1 if i%2 else 1]:
                env = dict(os.environ, PYTHONPATH=cmd if arm=='base' else os.environ.get('CANDIDATE_SOURCE','source'),
                           MARCH_CORE_BACKEND='rust',PYTHONHASHSEED='0')
                result = subprocess.check_output([sys.executable,'-B',__file__,'one',directory,checkpoint], env=env)
                data[arm].append(json.loads(result))
                (directory/f'speed-{checkpoint}.json').write_text(json.dumps(data,indent=2)+'\n')
                print(i,arm,flush=True)
        print(benchmark['compare'](data))

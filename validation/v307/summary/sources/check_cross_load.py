"""Exchange actual V307 return saves across backends and continue them."""
from argparse import ArgumentParser
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

cli=ArgumentParser(description=__doc__)
cli.add_argument('engine',type=Path)
cli.add_argument('out',type=Path)
opts=cli.parse_args()
sys.path[:0]=[str(opts.engine/'tests'),str(opts.engine/'source')]
from node_wait_fixture import HOME, arrival, column, issue, march, opening, record, restore, turn
from remake.campaign import digest
from remake.march_core import using_backend
from test_remake_winter_weather import Headless

opts.out.mkdir(parents=True,exist_ok=True)
origins={}
for backend in ('python','rust'):
    with using_backend(backend):
        record('cross_start',backend=backend)
        game=opening(home_days=9)
        march(game,extra=128)
        game=restore(game,compact=True)
        turn(game)
        turn(game)
        assert column(game)['reason']=='node_wait_return'
        normal,compact=game.export_save(),game.export_save(compact=True)
        raw=zlib.decompress(base64.b64decode(compact['deflate']))
        assert json.loads(raw)==normal['state']
        origins[backend]=(game,normal,compact,raw)
        for label,data in (('ordinary',normal),('compact',compact)):
            (opts.out/f'{backend}-{label}.save.json.gz').write_bytes(gzip.compress(
                json.dumps(data,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))

assert origins['python'][1]==origins['rust'][1]
checks={}
for exporting, receiving in (('python','rust'),('rust','python')):
    prior,normal,compact,raw=origins[exporting]
    with using_backend(receiving):
        record('cross_restore',exporting=exporting,receiving=receiving)
        trial=Headless(prior.catalog)
        trial.load_save(compact,0)
        assert trial.export_save()==normal and column(trial)['supply']['periods']==[]
        turn(trial)
        last=column(trial)
        bag=last['supply']['remaining']
        assert (last['supply']['clock_tick'], last['supply']['consumed'],bag)==(30,63,3)
        stock=trial.state.cities[HOME].grain
        issue(trial,'arrivals')
        assert trial.state.cities[HOME].grain==stock+bag and not trial.state.extension['travel']['marches']
        checks[f'{exporting}->{receiving}']=dict(checkpoint_state=digest(normal['state']),
            ordinary_checksum=normal['checksum'],compact_checksum=compact['checksum'],
            compact_raw_bytes_sha256=sha256(raw).hexdigest(),settled_state=digest(trial.to_dict()),
            returned_grain=bag,rng=trial.to_dict()['rng'])
assert len({r['settled_state'] for r in checks.values()})==1
(opts.out/'cross-load.json').write_text(json.dumps(checks,indent=2)+'\n')

"""Inject a single candidate component into a fresh diagnostic control worker."""
import json
from pathlib import Path
from subprocess import check_output, run
import sys
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
candidate = json.loads((here/'builds.json').read_text())['builds']['B']['commit']


def source(name):
    return check_output(['git','show',candidate+':source/remake/transport_'+name+'.py'],
                        cwd=here, text=True)


def setup(component):
    if component == 'key':
        return """from functools import cached_property
from remake.transport_demands import Demand
Demand.key = cached_property(Demand.key.fget)
Demand.key.__set_name__(Demand, 'key')
"""
    if component == 'scheduler':
        part = source('coordination')
        function = part[part.index('def _run_recovery('):part.index('def _complete(')]
        return 'from remake import transport_coordination as tc\nexec('+repr(function)+',vars(tc))\n'
    return ('from remake import transport_offer_cache as otc, transport_candidates as otcand\n'
            'exec('+repr(source('offer_cache'))+',vars(otc))\n'
            'exec('+repr(source('candidates'))+',vars(otcand))\n')


if __name__ == '__main__':
    url, save = sys.argv[1:]
    runner = (here.parent/'observer-allocations/sites.mjs').read_text()
    runner = runner.replace("new URL(mode+'.py',import.meta.url)", "moduleFile")
    with TemporaryDirectory() as temp:
        js = here/'.isolate.mjs'
        with js.open('x') as fh:
            fh.write(runner.replace('callers','work'))
        try:
            for feature in ('scheduler','key','assembly'):
                probe = Path(temp)/'code.py'
                probe.write_text(setup(feature)+(here/'work.py').read_text())
                run(['node',js,url,save,'work',here/'raw'/f'only-{feature}.json',probe],check=True)
        finally:
            js.unlink()

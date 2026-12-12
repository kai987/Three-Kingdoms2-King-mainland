"""Exercise each independent quote component on a fresh control worker."""
import ast
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
import json

here = Path(__file__).resolve().parent
candidate = json.loads((here/'builds.json').read_text())['builds']['B']['commit']
# Install only the indicated definitions. Several changes share a module.
changes = {
    'control': {},
    'routes': {'winter_travel':('_planning_forecasts',),
               'winter_forecast':('_projection_inputs','ration_profile','_estimate_uncached')},
    'cargo': {'logistics_rules':('_apply_weights',), 'winter_travel':('_cached_cargo',),
              'winter_forecast':('_net_cargo',)},
    'economy': {'faction_economy':('Forecast','_monthly_schedule','_forecast_batch','plan')},
    'receipts': {'transport_candidates':('Pass',)},
}


def setup(component):
    code = ''
    for module, names in changes[component].items():
        raw = check_output(['git','show',candidate+':source/remake/'+module+'.py'],cwd=here,text=True)
        lines = raw.splitlines(keepends=True)
        body = 'from itertools import chain, repeat\n' if component == 'cargo' else ''
        nodes = [n for n in ast.parse(raw).body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
        assert len(nodes) == len(names)
        for node in nodes:
            first = min([node.lineno]+[d.lineno for d in node.decorator_list])
            body += ''.join(lines[first-1:node.end_lineno])+'\n'
        code += f'from remake import {module} as owner\nexec({body!r}, vars(owner))\n'
    return code


extra = """
import sys
from remake.transport_demands import Demand
watch(Demand, '__eq__')
old_update = Counter.update
def measured_update(self,*args,**kwargs):
    if args and args[0] and sys._getframe(1).f_code.co_name == '_city_offer_page':
        counts['page_counter_updates'] += 1
    return old_update(self,*args,**kwargs)
Counter.update = measured_update
"""

if __name__ == '__main__':
    import sys
    url, save = sys.argv[1:]
    runner = (here.parent/'observer-allocations/sites.mjs').read_text()
    runner = runner.replace("new URL(mode+'.py',import.meta.url)", "moduleFile")
    with TemporaryDirectory() as temp:
        js = here/'.isolate.mjs'
        with js.open('x') as fh:
            fh.write(runner.replace('callers','work'))
        try:
            for feature in changes:
                probe = Path(temp)/'code.py'
                probe.write_text(setup(feature)+(here/'work.py').read_text()+extra)
                run(['node',js,url,save,'work',here/'raw'/f'only-{feature}.json',probe],check=True)
        finally:
            js.unlink()

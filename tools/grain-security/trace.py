import sys,json
from pathlib import Path
sys.path.insert(0,'tools/grain-security')
import observe
from remake import grain_flow,taxation
observe.ROOT=Path('build/grain-security/trace')
register=taxation.register
def watch(state,city):
    old=state.extension['taxation']['cities'].get(city.id)
    row=register(state,city)
    if old and old is not row and 'flow' in old and old['flow']['borrowed']:
        print(json.dumps(dict(city=city.id,turn=state.turn,day=state.day,old=old['flow'],now=row['flow'])),flush=True)
    return row
taxation.register=watch
observe.one('forecast','20810/210-11')

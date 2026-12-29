from pathlib import Path
import sys,json
sys.path.insert(0,'tools/grain-security')
import observe
from remake import grain_flow
observe.ROOT=Path('build/grain-security/check-cause')
valid=grain_flow.valid
def trace(s,f):
    result=valid(s,f)
    if not result:
        for k,v in s.extension['taxation']['cities'].items():
            if v['flow'] is f:
                print(json.dumps(dict(city=k,turn=s.turn,flow=f,owner=v['owner'],closed=v['closed'],month=s.year*12+s.month)),flush=True)
    return result
grain_flow.valid=trace
observe.one('debt','18402/198-03')

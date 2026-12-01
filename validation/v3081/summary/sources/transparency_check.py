import gzip, json, sys
from pathlib import Path
from v3081_analysis import events_at, read
from remake.campaign import verified_save_content
root, out=map(Path,sys.argv[1:])
result={}
for v in ('3043','308'):
    control=root/'transparency'/v
    study=root/'discovery/227-02-2026'/v
    def turns(p):
        with events_at(p) as handle:
            return [r['data'] for line in handle if (r:=json.loads(line))['stream']=='run']
    rows=turns(control); actual=turns(study)
    assert len(rows)==108 and rows==actual
    left,right=[verified_save_content(read(p/'terminal.json.gz')) for p in (control,study)]
    assert left==right
    result[v]={'scenario':'227-02','seed':2026,'unobserved_backend':read(control/'run.json')['backend'],'observed_backend':read(study/'run.json')['backend'],'identical_turns':len(rows),'terminal_save_equal':True,'terminal_save_checksum':read(control/'terminal.json.gz')['checksum']}
out.write_text(json.dumps(result,indent=2)+'\n')

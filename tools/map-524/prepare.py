"""Reuse the portrait import and landmark tools from 5.17 with the 5.21 orientation fix."""
import hashlib
import json
from pathlib import Path

b=Path('build/m524')
d=Path('docs/verification/map-524')
def read(path):
    return json.loads(path.read_text())

def records(path):
    return list(map(json.loads,path.read_text().splitlines()))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def prepare():
    for folder in ('ref','raw','tiles','meta','measured'):
        (b/folder).mkdir(exist_ok=True,parents=True)
    assert sha(b/'model.task')=='64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
    assert sha(b/'sface.onnx')=='0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79'
    previous=d.parent/'map-522'
    baseline=records(previous/'baseline.jsonl')
    for row,choice in zip(baseline,records(previous/'selection.jsonl'),strict=True):
        assert row['num']==choice['num']
        x,y,w,_=choice['frame']
        row['crop']=[(x-w/2)/1000,(y-w/2)/1000,w/1000]
        assert sha(b/'old/game'/row['path'][1:])==choice['sha']
    (b/'baseline.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in baseline))
    sets=read(d/'sets.json')
    (b/'sheets.json').write_text(json.dumps({key:dict(n=int(len(ids)**.5),ids=ids) for key,ids in sets.items()}))
    from517=Path('tools/map-517')
    imp=(from517/'import.cjs').read_text()
    imp=imp[:imp.index('const revision=')]+'const revision=524;\n'+imp[imp.index('const d='):]
    imp=imp.replace("d+'sheets.json'","b+'sheets.json'").replace("d+'baseline.jsonl'","b+'baseline.jsonl'")
    # Full paintings have no atlas seams and retain the native resolution.
    (b/'import.cjs').write_text(imp.replace('Math.min(width,height)-8','n===1?w:Math.min(width,height)-8'))
    measure=(from517/'measure.py').read_text()
    measure=measure[:measure.index('revision=int')]+'revision=524\n'+measure[measure.index('b=Path('):]
    (b/'measure.py').write_text(measure.replace("d/'baseline.jsonl'","b/'baseline.jsonl'").replace("d/'sheets.json'","b/'sheets.json'"))
    scan=Path('tools/map-521/scan.py').read_text()
    score=Path('tools/map-521/rescore.py').read_text()
    install=(from517/'install.py').read_text()
    (b/'landmarks.py').write_text('from pathlib import Path\nfrom hashlib import sha256\nimport cv2, numpy as np, math\n'+
        scan[scan.index('def aligned'):scan.index('data=[]')]+
        score[score.index('cv2.setNumThreads'):score.index('def validate')].replace('m520','m524')+
        install[install.index('def frame('):install.index('base=records')])

if __name__=='__main__':
    prepare()

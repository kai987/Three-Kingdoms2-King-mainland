"""Check co-visible edges at every selectable value. No cross-period overlays."""
from pathlib import Path
import json
import numpy as np
import shapely as sh

work=Path('build/border-slider')
source=work/'site'
arcs=json.loads((source/'arcs.json').read_text())
files=sorted((source/'dates').glob('*.json'))
assert len(files)==60
uses={}
for bit,file in enumerate(files):
    for e in json.loads(file.read_text())['edges']:
        if len(e['line'])==2:
            assert type(e['line'][1]) is int and not e['water']
            parts=[abs(e['line'][1])]
        else:
            parts=(''.join(e['line'])+e['water']).split('M')[1:]
        for item in parts:
            assert not uses.get(item,0)&(1<<bit)
            uses[item]=uses.get(item,0)|(1<<bit)
ids=[k for k in uses if type(k) is int]
fixed=[k for k in uses if type(k) is str]
mask=np.array([uses[k] for k in ids+fixed],dtype=np.uint64)
static=[sh.LineString(np.fromstring(k.replace('L',' '),sep=' ').reshape(-1,2)) for k in fixed]


def flatten(controls):
    # Cubic chord error bounded by max |second derivative| / (8 n²).
    a,b,c,d=(controls[i:i+len(controls)-1:3] for i in range(4))
    error=.75*np.maximum(np.linalg.norm(a-2*b+c,axis=1),np.linalg.norm(b-2*c+d,axis=1))
    count=np.maximum(2,np.ceil(np.sqrt(error/.001))).astype(int)
    i=np.repeat(np.arange(len(count)),count)
    t=((np.arange(i.size)-(count.cumsum()-count)[i])/count[i])[:,None]
    u=1-t
    pts=u**3*a[i]+3*u*u*t*b[i]+3*u*t*t*c[i]+t**3*d[i]
    return sh.LineString(np.vstack((pts,d[-1])))


def inspect(level):
    rows=json.loads((work/f'level-{level}.json').read_text())
    if level==0:
        lines=[sh.LineString(np.reshape(arcs[str(k)][0],(-1,2))/32) for k in ids]
    else:
        controls=[rows[str(k)] if level!=100 else arcs[str(k)][1] for k in ids]
        lines=[flatten(np.reshape(ctrl,(-1,2))/64) for ctrl in controls]
    lines=np.array(lines+static)
    simple=sh.is_simple(lines)
    assert simple.all(), (level,[ids[i] if i<len(ids) else i for i in np.where(~simple)[0]])
    a,b=sh.STRtree(lines).query(lines[:len(ids)])
    pairs=(a<b)&((mask[a]&mask[b])!=0)
    a,b=a[pairs],b[pairs]
    good=sh.relate_pattern(lines[a],lines[b],'FF*F*****')
    assert good.all(),(level,[(ids[i],j) for i,j in zip(a[~good],b[~good])][:10])
    return len(a)


print('maps',len(files),'curved',len(ids),'fixed sections',len(fixed),flush=True)
for level in range(101):
    print(level,inspect(level),'checked pairs',flush=True)

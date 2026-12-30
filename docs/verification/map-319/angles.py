"""Measure contact tangents on browser paths independently of the branch fitter."""
import re, json, math, sys
from collections import defaultdict
from pathlib import Path
base=Path('build/m319')
name=sys.argv[1] if len(sys.argv)>1 else 'current'
reports=json.loads((base/'accepted-ramps.json').read_bytes())
def angle(a,b):
    return math.atan2(b[1]-a[1],b[0]-a[0])
def gap(a,b):
    return abs((180+math.degrees(a-b))%360-180)

print('圖','接入口','主線到支線','支線到主線','接回支線','兩弧相接',sep='\t')
assert len(reports)==90
for key,rows in reports.items():
    data=json.loads((base/name/(key+'.json')).read_bytes())
    points=defaultdict(list)
    for path in data['trails']:
        for op,values in re.findall('([MLQ])([^MLQ]+)',path):
            v=list(map(float,values.split()))
            p=v[-2:]
            if op!='M':
                points[tuple(prev)].append(angle(prev,v[:2]))
                points[tuple(p)].append(angle(p,v[:2] if op=='Q' else prev))
            prev=p
    for record in rows:
        a,b=record['ramp']
        assert a['b']==b['a']
        h=angle(a['a'],a['c'])
        fork=points[tuple(a['a'])].copy()
        fork.remove(h)
        tail=points[tuple(b['b'])].copy()
        tail.remove(angle(b['b'],b['c']))
        assert len(fork)==2 and len(tail)==1
        mid=points[tuple(a['b'])]
        assert len(mid)==2
        values=(min(gap(h,i+math.pi) for i in fork),min(gap(h,i) for i in fork),
                gap(angle(b['c'],b['b']),tail[0]),gap(mid[0],mid[1]+math.pi))
        assert max(values[:2])<=25 and max(values[2:])<=2,(key,values)
        print(key,','.join(map(str,a['a'])),*(round(v,4) for v in values),sep='\t')

from pathlib import Path
from collections import defaultdict,Counter
import json
base = Path('docs/verification/frontier-clerks')
build = Path('build/clerks')
sheets=json.loads((base/'sheets.json').read_text())
def entries():
    for k,(zone,x,y,sha) in json.loads((build/'local.json').read_text()).items():
        _,culture,slot = k.split('-')
        if culture!='zhouhu':
            yield culture,int(slot)>3,k,zone,x,y,sha
    for k,(zone,x,y,sha) in json.loads((build/'tiles.json').read_text()).items():
        page, index = k.split('-')
        i,j = map(lambda n:int(n)-1,index)
        spec = sheets[page]
        if isinstance(spec,dict):
            culture,female = spec['cells'][i][j].split('/')
            female = female=='f'
        elif len(spec)==2:
            culture,female=spec[i//2],bool(i%2)
        else:
            culture,female=spec[i],j>=3
        yield culture,female,k,zone,x,y,sha

def candidates():
    people = defaultdict(list)
    for c,g,k,z,x,y,h in entries():
        if z not in range(6) or y>16 or abs(x)>36: continue
        people[c,g].append((k,z,x,y,h))
    return people

if __name__=='__main__':
    all_people = candidates()
    for g in (False,True):
        pools={c:v for (c,sex),v in all_people.items() if g==sex}
        need = {c:6-len(v) for c,v in pools.items() if len(v)<6}
        print('women' if g else 'men',len(pools),Counter(z for v in pools.values() for k,z,*_ in v),'gap', sum(need.values()),need)

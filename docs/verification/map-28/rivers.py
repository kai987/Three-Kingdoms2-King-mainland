"""Check named downstream destinations independently of the paint compiler."""
from xml.etree import ElementTree as xml
from collections import defaultdict
import json
from pathlib import Path
game = Path("game")
shape = xml.parse(game/'map-source/historic-water.svg').getroot()
masks = defaultdict(set)
for node in shape.iter():
    key = node.get('data-river') or node.get('data-lake')
    if not key:
        continue
    for rect in node:
        if rect.tag.endswith("rect"):
            x,y,w,h = [int(rect.attrib[k]) for k in ('x','y','width','height')]
            masks[key].update((i,j) for i in range(x-136,x-136+w,2) for j in range(y,y+h,2))
rivers = json.loads((game/'config/atlas-28.json').read_text())['rivers']
lakes = json.loads((game/'config/atlas-28.json').read_text())['lakes']
# Indicate the reviewed mouth and the predominant downstream component.
# The lower Yalong was part of the upper Yangtze in the 2.7 linework.
directions = {
    'shule':('edge','W'), 'dang':('shule','N'), 'hei':('juyan','N'),
    'shiyang':('xiuze','N'), 'bayin':('keluke','S'), 'keluke_out':('tuosu','S'),
    'buha':('qinghai','S'), 'huangshui':('yellow','E'), 'yellow_head':('yellow','E'),
    'qin':('yellow','S'), 'jinsha':('yalong','E'), 'yalong_head':('yalong','E'),
    'dadu':('min','S'), 'wu':('yangtze','N'), 'lishui':('dongting','E'),
    'zi':('dongting','N'), 'xiu':('pengli','E'), 'fu_jiangxi':('pengli','N'),
    'xin':('pengli','W'), 'rao':('pengli','W'), 'yuxi':('yangtze','E'),
    'si':('huai','S'), 'qian':('sea','E'), 'min_fujian':('sea','E')
}
assert directions.keys()==rivers.keys()
results = {}
for name, (label,dest,width,pts) in rivers.items():
    x,y = pts[-1]
    dx,dy = x-pts[0][0], y-pts[0][1]
    target,direction = directions[name]
    assert target==dest and {'W':-dx,'E':dx,'N':-dy,'S':dy}[direction]>0, name
    if dest=='edge':
        assert x==0
    elif dest=='sea':
        assert x>1100 and (y<500 if name=='qian' else y>600)
    elif dest in rivers:
        assert pts[-1] in rivers[dest][3]
    elif dest in lakes:
        inside = False
        poly = lakes[dest][1]
        for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]):
            if (b>y)!=(d>y) and x<a+(y-b)*(c-a)/(d-b):
                inside = not inside
        assert inside,name
    else:
        cells = masks['yangtze' if dest=='yalong' else dest]
        assert (x//2*2,y//2*2) in cells,name
    results[name] = [label,direction,pts[0],pts[-1],dest]
# Test a local reversal as well as the broader direction of the Jinsha.
line = rivers['jinsha'][3]
turn = line.index([41,625])
assert line[turn-1][1]<line[turn][1] and line[turn+2][1]<line[turn][1]
print(json.dumps(results,ensure_ascii=False,indent=1))

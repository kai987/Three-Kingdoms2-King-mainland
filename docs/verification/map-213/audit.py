"""Read-only measurements on the distributed WebP, the relief grid and the clean hydrography."""
import base64
from statistics import median
import struct
import zlib
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT/'game'
sys.path.insert(0, str(GAME))
from build_portrait_manifest import png_pixels


# Compare 11 by 11 neighbourhoods to avoid relying on an isolated summit.
SITES = {'lvliang':(680,180), 'fen':(720,180), 'taihang':(753,180), 'changshan':(798,180), 'jizhong':(860,180), 'yanshan':(914,50),'ji_south':(914,132),'ye':(796,254),'yellow_loess':(535,222),'wei_valley':(489,329),'qinling':(489,365),'hanzhong':(425,415),'longmen':(155,455),'chengdu':(222,503),'jianghan':(699,508),'lower_yangtze':(1078,432),'taiwan_west':(1149,708),'taiwan_spine':(1167,708)}


def profiles():
    heights = zlib.decompress((GAME/'map-source/regional-metres.zlib').read_bytes())
    assert len(heights) == 1352*1024*2
    def metres(x,y):
        return struct.unpack_from('<H',heights,(1352*y+x)*2)[0]
    values={name:median(metres(x+i,y+j) for i in range(-5,6) for j in range(-5,6))
            for name,(x,y) in SITES.items()}
    assert values['lvliang'] > values['fen'] < values['taihang']
    assert values['taihang'] > values['changshan'] > values['jizhong']
    assert values['yanshan'] > values['ji_south']
    assert max(values[k] for k in ('changshan','jizhong','ye','ji_south')) < 200
    assert values['yellow_loess'] > values['wei_valley'] < values['qinling'] > values['hanzhong']
    assert values['longmen'] > values['chengdu'] > values['jianghan']
    assert values['lower_yangtze'] < 100 and values['taiwan_west'] < values['taiwan_spine']
    return {key:[*SITES[key],m] for key,m in values.items()}


def audit():
    data = json.loads((GAME/'map-relief.js').read_text().split('=',1)[1].strip(' ;\n'))
    width, height = data['width'], data['height']
    types = bytes(c >> 6 for c in base64.b64decode(data['runs']) for _ in range((c & 63)+1))
    assert len(types)==width*height and (width,height,data['step'])==(676,512,2)
    _, water = png_pixels((GAME/'map-source/hydrology-ground.png').read_bytes(), (1352,1024))
    name = GAME/'assets/map-regions.webp'
    raw = name.read_bytes()
    assert len(raw) < 16*1024*1024
    output = subprocess.check_output(['dwebp',str(name),'-quiet','-ppm','-o','-'])
    kind, size, depth, pixels = output.split(b'\n',3)
    assert (kind,size,depth,len(pixels)) == (b'P6',b'5408 4096',b'255',5408*4096*3)

    spec = json.loads((GAME/'map-source/atlas-water.json').read_bytes())
    extra = {p for start,length in spec['spans'] for p in range(start,start+length)}
    additions = {p for start,n in spec['added'] for p in range(start,start+n)}
    retired = {p for start,n in spec['removed'] for p in range(start,start+n)}
    assert not (additions & retired)
    counts = collections.Counter()
    differences = collections.defaultdict(list)
    errors = []
    regions = {}
    for cell,cost in enumerate(types):
        y,x = divmod(cell,width)
        u,v = x*2,y*2
        offset = (1352*v+u)*4
        original = cost and water[offset:offset+3] in (bytes([0,42,248]),bytes([33,69,255]))
        inland = cell in additions or (original and cell not in retired)
        assert bool(inland)==(cell in extra)==(cost==3),cell
        category = 'sea' if not cost else 'river' if inland else 'land'
        counts[category] += 1
        # Average the four central display pixels of each two-unit world cell.
        p = ((v*4+3)*5408+u*4+3)*3
        r,g,b = (sum(pixels[p+i+j] for j in (0,3,16224,16227))//4 for i in range(3))
        differences[category].append(b-r)
        if (category != 'land') != (b-r >= 35):
            errors.append([category,u,v,r,g,b])
    for label,x,y in [('dunes',135,83),('alpine',58,360),('steppe',534,42),('central',815,330),
                      ('basin',381,510),('karst',310,760),('peninsula',1274,161),('Taiwan',1140,706),
                      ('Hainan',541,912),('Luzon',1143,962),('ocean',1230,532)]:
        pos = [3*((4*y+j)*5408+4*x+i) for j in range(-24,24) for i in range(-24,24)]
        regions[label]=[sum(pixels[p+c] for p in pos)//len(pos) for c in range(3)]
    assert len({tuple(r) for r in regions.values()}) == len(regions)

    aliases = json.loads((GAME/'assets/map-presentation.json').read_bytes())['road_center_corrections']['backgrounds']
    scenarios = []
    for file in sorted((GAME/'data/campaigns').glob('*.json')):
        if file.name=='index.json':
            continue
        world=json.loads(file.read_bytes())['world']
        assert [world[k] for k in ('x','y','width','height')]==[0,0,1352,1024]
        assert aliases[world['background']]=='/assets/map-road-centers.png'
        scenarios.append(file.stem)
    assert len(scenarios)==29
    assert sum(counts.values()) == width*height and counts['sea'] > 87016
    return dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), scenarios=scenarios,
                cells=counts, blue_minus_red={k:[min(d),max(d)] for k,d in differences.items()},
                errors=errors, regions_rgb=regions, projected_metres=profiles())


if __name__ == '__main__':
    report = audit()
    print(json.dumps(report,indent=2))
    if report['errors']:
        sys.exit('Water colour classification failed. See raw cell coordinates.')

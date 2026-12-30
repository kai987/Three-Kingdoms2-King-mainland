"""Extend the existing 5.56 GIS viewer without editing its files."""
import json
from pathlib import Path
from shutil import copyfile
from remake.world_campaign import realm_preview

report = Path('build/m550/rivers/report')
prior, page = report/'map556', report/'map557'
page.mkdir(exist_ok=True, parents=True)
for file in prior.iterdir():
    if file.is_file():
        copyfile(file,page/file.name)
for name in ['map-zhouhu.js','map-survey-view.js']:
    copyfile('game/'+name,page/name)
copyfile('docs/verification/map-557/zhouhu.geojson',page/'zhouhu.geojson')
island = json.loads((page/'map-zhouhu.js').read_text().split('GameZhouhu=')[1].rstrip(';\n'))
openings = json.loads((page/'openings.json').read_text())
color = realm_preview()['faction_colors']['realm_zhouhu']
for row in openings['catalog'].values():
    row['sites']['zhouhu'] = [*island['site'][0],'州胡',None,'realm_zhouhu']
    row['colors']['realm_zhouhu'] = color
(page/'openings.json').write_text(json.dumps(openings,ensure_ascii=False,separators=(',',':')))
lines = json.loads((page/'lines.json').read_text())
lines['roads'].extend(island['access'][2])
lines['ports'].append(island['pier'][0])
with (page/'ports.tsv').open('a') as tsv:
    dry,sea,_ = island['pier']
    print(island['port'],'sea',*dry,*sea,*dry,.0625,0,2.8,sep='\t',file=tsv)
(page/'lines.json').write_text(json.dumps(lines,ensure_ascii=False,separators=(',',':')))
html = (page/'index.html').read_text()
for a,b in [
    ('5.56','5.57'),('河海分界与郡界','州胡海港与郡界'),
    ('<a href="survey.gpkg">区界与航段','<a href="zhouhu.geojson">州胡推定线位</a><a href="survey.gpkg">5.56 区界与航段'),
    ('<script src="map-gis-data.js"></script>',''),
    ('<script src="map-survey-view.js">','<script src="map-gis-data.js"></script><script src="map-zhouhu.js"></script><script src="map-survey-view.js">'),
    ('const places={','const places={"州胡 · 济州岛（推定）":[126.65,33.5,31],'),
    ("const names=['luoyang'", "const names=['zhouhu','luoyang'"),
    ('id="lines">','id="lines" checked>')]:
    assert a in html,a
    html = html.replace(a,b)
(page/'index.html').write_text(html)
print('GIS atlas:',len(openings['catalog']),'editions',page)
for f in Path('docs/verification/map-557').glob('*.jpg'):
    copyfile(f,page/f.name)
copyfile('tools/map-557/storm.html',page/'storm.html')

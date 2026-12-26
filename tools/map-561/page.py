"""Extend the 5.59 survey viewer with the very same dated station and approaches."""
from pathlib import Path
from shutil import copyfile
import json

out=Path('build/m561')
prior=Path('build/m550/rivers/report/map559')
dest=prior.with_name('map561')
dest.mkdir(exist_ok=True)
for f in prior.iterdir():
    if f.is_file() and f.suffix not in ('.html','.jpg'):
        copyfile(f,dest/f.name)
for name in ('map-xiyu','map-survey-view','map-realms'):
    copyfile('game/'+name+'.js',dest/(name+'.js'))

def write(file,data):
    (dest/file).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))

table=json.loads((dest/'map-xiyu.js').read_text().split('GameXiyu=')[1].strip()[:-1])
catalog=json.loads((prior/'openings.json').read_text())
results=json.loads((out/'expected.json').read_text())
assert catalog['catalog'].keys()==results.keys()
for date,row in catalog['catalog'].items():
    record=results[date]
    station=table['liuzhong' if int(date)<table['cut'] else 'haitou']
    xy,seat,pos,_=station['site']
    assert seat==record['seat'] and pos==record['position']
    site=row['sites']['xiyu']
    site[:3]=[*xy,'西域長史府 · '+seat]
    site[4]=record['owner']
    if site[4]!='realm_xiyu':
        for field in ['colors','labels']:
            row[field].pop('realm_xiyu')
write('openings.json',catalog)
lines=json.loads((prior/'lines.json').read_text())
gis=json.loads((dest/'map-gis-data.js').read_text().split('GameGISData=')[1].strip()[:-1])
for a,b,parts,_ in gis['roads']:
    if 'xiyu' in (a,b):
        for part in parts:
            lines['roads'].remove(part)
write('lines.json',lines)
html=(prior/'index.html').read_text()
for old,new in [('5.59','5.61'),('海岸、势力题名与共用航道','西域长史府分期'),
                ('<script src="map-survey-view.js">','<script src="map-xiyu.js"></script><script src="map-survey-view.js">'),
                ('const places={','const places={"柳中与海头":[90.8,41.45,182],'),
                ("const names=[","const names=['xiyu',"),
                ('of data.roads)','of data.roads.concat(snapshot.stationRoads))'),
                ('snapshot={sites,','snapshot={stationRoads:GameSurveyView.station(date).roads.flatMap(r=>r[2]),sites,')]:
    assert old in html
    html=html.replace(old,new)
(dest/'index.html').write_text(html)

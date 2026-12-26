"""Build the independent local inspection page from the 5.61 viewer."""
from pathlib import Path
from shutil import copyfile
import json

from remake import world_campaign as world

prior = Path('build/m550/rivers/report/map561')
dest = prior.with_name('map563')
dest.mkdir(exist_ok=True)
for f in prior.iterdir():
    if f.is_file() and f.suffix not in ('.html','.jpg'):
        copyfile(f,dest/f.name)
for key in ('map-india','map-realms','map-survey-view'):
    copyfile('game/'+key+'.js',dest/(key+'.js'))
data = json.loads((dest/'map-india.js').read_text().split('=',1)[1].strip(';\n'))
expected = json.loads(Path('build/m563/expected.json').read_text())
catalog = json.loads((prior/'openings.json').read_text())
assert catalog['catalog'].keys()==expected.keys()
colors = world.realm_preview(owners=world.LATE_OWNERS)['faction_colors']
for date,row in catalog['catalog'].items():
    for id,owner in expected[date]['owners'].items():
        point,name,*_ = data['sites'][id]
        row['sites'][id]=[*point,name,len(row['sites'])+1,owner]
        row['labels'][owner]=expected[date]['forces'][owner][0]
        row['colors'][owner]=colors[owner]
(dest/'openings.json').write_text(json.dumps(catalog,ensure_ascii=False,separators=(',',':')))
html=(prior/'index.html').read_text()
for a,b in [('5.61','5.63'),('西域长史府分期','旁遮普与德干分期'),
            ('<script src="map-survey-view.js">','<script src="map-india.js"></script><script src="map-survey-view.js">'),
            ('const places={','const places={"旁遮普":[75,31,95],"德干":[77,19,95],'),
            ('const names=[',"const names=['paithan','ujjain',"),
            ('of data.roads.concat(snapshot.stationRoads))',
             'of data.roads.concat(snapshot.stationRoads,GameIndia.roads.flatMap(r=>r[2])))')]:
    assert a in html,a
    html=html.replace(a,b)
(dest/'index.html').write_text(html)

"""Extract selected representative points from the Pleiades GIS CSV archive."""
import csv,io,zipfile,json
from pathlib import Path
selection=[569531631,59993,59942,59668,59885,961886,971886,971739,971878,961905,59669,961874,961873,59915,74261593,961901,59666,971894]
with zipfile.ZipFile('build/m507/pleiades.zip') as z:
    src=csv.DictReader(io.TextIOWrapper(z.open('data/gis/places.csv'),encoding='utf-8-sig'))
    points={int(p['id']):[p['title'],float(p['representative_longitude']),float(p['representative_latitude']),p['location_precision'],p['uri']]for p in src if int(p['id']) in selection}
assert set(points)==set(selection)
Path('tools/map-507/gazetteer.json').write_text(json.dumps(points,ensure_ascii=False,indent=1,sort_keys=True)+'\n')

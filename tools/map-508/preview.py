"""Build the 90-scene companion for the local 5.03 audit, leaving its evidence intact."""
import json,csv,html,shutil
from pathlib import Path
tool=Path('tools/map-508')
review=Path('docs/verification/map-508')
target=Path('build/m503/public/map508')
target.mkdir(parents=True,exist_ok=True)
table=[row.split('|') for row in Path('tools/map-503/history.txt').read_text().splitlines() if row and not row.startswith('#')]
catalog={k:dict(id=k,name=v,items=[]) for k,v,_,_,alt in json.loads(Path('tools/map-507/cast.json').read_text()) if not alt}
with (review/'timeline.tsv').open() as f:
    for chapter,k,who,group,kind in list(csv.reader(f,delimiter='\t'))[1:]:
        if group=='-':continue
        _,era,topic,state,note,_=table[int(group)-1]
        path='loading/'+('' if k in {'river-dusk','winter-beacon','red-fleet','spring-town'} else 'history/')
        urls=[path+size+k+'.webp' for size in ('','4k/')]
        for url in urls:assert (Path('game/assets')/url).is_file(),url
        catalog[chapter]['items'].append(dict(n=int(group),era=html.escape(era),topic=html.escape(topic),
           state=state,note=html.escape(note),small=urls[0],large=urls[1],fresh=k.startswith('record-')))
assert all(x['items'] for x in catalog.values())
assert sum(len(x['items']) for x in catalog.values())==90
dst=target/'loading'
if not dst.exists():dst.symlink_to(Path('game/assets/loading').resolve(),target_is_directory=True)
assert dst.resolve()==Path('game/assets/loading').resolve()
(target/'index.html').write_text((tool/'preview.html').read_text().replace('__DATA__',json.dumps(list(catalog.values()),ensure_ascii=False)))
shutil.copyfile(review/'coverage.csv',target/'coverage.csv')

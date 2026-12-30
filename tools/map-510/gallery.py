"""Build a local 90-group index referencing the exact game files."""
import csv,json
from pathlib import Path
v=Path('docs/verification/map-510')
dst=Path('build/m503/public/map510')
groups=list(csv.DictReader((v/'coverage.csv').open(encoding='utf-8-sig')))
frames=list(csv.DictReader((v/'frames.tsv').open(),delimiter='\t'))
assert len(groups)==90 and len(frames)==209
titles={r['key']:r['caption'] for r in frames[:-1]}
for group in groups:
    group['plates']=[]
    for k in group.pop('individual_scenes').split():
        tier=k in {'spring-town','winter-beacon','river-dusk','red-fleet'}
        preview=('refined/' if tier else 'history/')+k+'.webp'
        large=('' if tier else 'history/')+'4k/'+k+'.webp'
        for url in (preview,large):assert (Path('game/assets/loading')/url).is_file()
        group['plates'].append([titles[k],preview,large])
page=Path('tools/map-510/gallery.html').read_text()
(dst/'events.html').write_text(page.replace('/*GROUPS*/',json.dumps(groups,ensure_ascii=False)))

"""Hash the offline inputs and check every deployed tile against the encoded output."""
from pathlib import Path
import hashlib,csv
out=Path('docs/verification/map-548')
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
sources=[
    'build/m426/{name}.raw'.format(name=n) for n in ['height','slope','form','relief','shade']
]+['build/m510/'+n+'.raw' for n in ['height','slope','form','relief','shade','mass','ridge',
    'light','elevation','texture','settlement','shore','marsh','islet']]
sources+=['build/m50w/marsh.raw','build/m50w/islet.raw','build/m506/Ecoregions2017.zip',
    'build/m507/height.bin','build/m510/rivers_lake_centerlines.zip','build/m510/lakes.zip',
    'build/m511/shore.raw','build/m512/corridors.raw','build/m512/clearings.raw','build/m545/after/catalog.json',
    'docs/verification/map-545/world.gpkg','game/map-gis-data.js','game/map-rim-data.js',
    'source/remake/survey_march_data.py','docs/verification/map-506/roads.tsv']
sources+=['build/m548/'+s+'.zip' for s in ('asia','au','si','eu')]
sources+=[('build/m50w/' if k<22 else 'build/m506/')+str(k)+'.rgb' for k in range(25)]
with (out/'inputs.sha256').open('w') as f:
    for src in sorted(sources):print(digest(Path(src)),src,sep='  ',file=f)
with (out/'panels.tsv').open() as f:
    entries=list(csv.DictReader(f,delimiter='\t'))
assert len(entries)==len({e['panel'] for e in entries})==198
for entry in entries:
    path=(Path('game/assets/map-426')/entry['panel']).with_suffix('.webp')
    assert digest(path)==entry['sha256'],path
with (out/'outputs.sha256').open('w') as f:
    for p in sorted(out.iterdir()):
        if p.name!='outputs.sha256' and p.is_file():print(digest(p),p,sep='  ',file=f)
print(len(sources),'inputs and',len(entries),'runtime assets verified')

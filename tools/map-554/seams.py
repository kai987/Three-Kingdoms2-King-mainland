"""Render controls from the old distance field. Verify all external neighbours too."""
from areas import *
import csv,subprocess,hashlib
control=root/'control'
seasons=['spring','summer','autumn','winter']
for season in seasons:(control/season).mkdir(parents=True,exist_ok=True)
(control/'survey.h').write_text((root/'survey.h').read_text().replace('build/m554/shore.raw','build/m548/shore.raw'))
(control/'draw.cpp').write_text((root/'draw.cpp').read_text().replace('"build/m554/"','"build/m554/control/"'))
ids=set(map(int,(root/'panels.txt').read_text().split()))
subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548',
                '-Itools/map-553',str(control/'draw.cpp'),'-o',str(control/'draw')],check=True)
subprocess.run([str(control/'draw'),*map(str,sorted(ids))],check=True)
prior_hashes={(r['season'],r['panel']):r['raw_sha256'] for r in csv.DictReader(
    Path('docs/verification/map-553/assets.tsv').open(),delimiter='\t')}
key=lambda i:f'eqc-{i%14-2}-{i//14-2}'
rows=[['season','tile','side','control','identical_pixels']]
def load(p):return np.memmap(p,mode='r',dtype='u1',shape=(2402,2498,3))
for s in seasons:
    for i in sorted(ids):
        f=key(i)+'.rgb'
        a=load(root/s/f)
        b=load(control/s/f)
        if s=='autumn':
            assert np.array_equal(b,load(Path('build/m548/raw')/f))
        else:assert hashlib.sha256(b).hexdigest()==prior_hashes[s,key(i)]
        for delta,axis,side in [(-1,1,'W'),(1,1,'E'),(-14,0,'N'),(14,0,'S')]:
            other=i+delta
            if other in ids and delta<0:continue
            def edge(img,first):
                return np.take(img,[0,1] if first else [-2,-1],axis=axis)
            ref=edge(load(root/s/(key(other)+'.rgb')),delta>0) if other in ids else edge(b,delta<0)
            assert np.array_equal(edge(a,delta<0),ref),(s,i,other)
            rows.append([s,key(i),side,key(other) if other in ids else 'baseline',ref.size//3])
with (out/'seams.tsv').open('w') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)
print(len(rows)-1,'exact raw joins incl. neighbours outside the changed set')

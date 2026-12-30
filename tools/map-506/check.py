"""Check art fits independently, including projections onto displayed land."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0,'tools/map-500-world')
import verify
base = Path('build/m506')
def unpack(p):
    return json.loads(p.read_bytes().split(b'GameGISData=')[1].strip()[:-1])
def check_anchors():
    old = unpack(Path('build/m50w/map-gis-data.js'))
    fresh = unpack(base/'map-gis-data.js')
    shore = np.memmap(base/'shore.raw','<i2','r',shape=(14400,14976))
    tested=set()
    for date,row in fresh['dates'].items():
        for k,site in row['sites'].items():
            for tier in ['normal','large','giant','outpost']:
                x,y = site[0]
                u,v,scale = (site[3] or {}).get(tier,(0,0,1))
                key=(x,y,u,v)
                if key in tested: continue
                tested.add(key)
                points=np.linspace([x,y],[x+u,y+v],1025)
                cells=(points*8).astype(int)
                assert (shore[cells[:,1],cells[:,0]]<0).all(),(date,k,tier)
            site[3]=old['dates'][date]['sites'][k][3]
    assert fresh==old
    print(len(tested),'unique approaches on land. Only artwork offsets/scales changed.')
if __name__=='__main__':
    check_anchors()
    verify.check_graph()
    # The old Mobei insert conflicts with the vegetation survey. It is now
    # painted continuously, so omit only the three 5.00 pilot comparisons.
    verify.pilots={}
    with (base/'outputs.sha256').open('w') as out:
        for season in ('autumn','spring','summer','winter'):
            verify.root=base/season
            print(season)
            verify.tiles()
            files=sorted((verify.root/'tiles').glob('*.webp'))
            assert len(files)==145
            for file in files:
                print(hashlib.sha256(file.read_bytes()).hexdigest(),file,sep='  ',file=out)

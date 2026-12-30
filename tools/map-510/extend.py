"""Build a new instance of the 5.06 renderer. Offset only the sampling grid,
keeping the original longitude, illumination and nonperiodic brush phase."""
from pathlib import Path
z=Path('build/m510')
s=Path('tools/map-500-world/paint.cpp').read_text()
s=s.replace('#include "../map-506/canopy.h"',Path('tools/map-506/canopy.h').read_text())
s=s.replace('#include "../map-506/seasons.h"',Path('tools/map-506/seasons.h').read_text())
for key in ['m426','m506','m50w']:s=s.replace('build/'+key+'/','build/m510/')
for old,new in [('W=14976,H=14400','W=17472,H=16800'),('Sample(int x,int y){','Sample(int x,int y){x+=4992;y+=4800;'),('band(const float *src,int x,int y){','band(const float *src,int x,int y){x+=4992;y+=4800;')]:
    assert s.count(old)==1
    s=s.replace(old,new)
(z/'landscape.h').write_text(s)

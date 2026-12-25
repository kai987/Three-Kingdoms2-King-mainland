"""Reuse the Map 5.12 brush program in one coordinate frame for all 196 panels."""
from pathlib import Path
import subprocess
t=Path('tools/map-548')
z=Path('build/m548')
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
s=Path('build/m512/rim.h').read_text()
# DEM, shore and ecology use full-size rasters. Low-frequency slope, shade,
# settlement and relief fields already cover both extents in the 5.10 build.
s=s.replace('"build/m510/','"build/m548/')
s=once(s,'const string out="build/m548/";','const string out="build/m510/";')
s=once(s,'struct Canopy {','''const auto thorn=zone("thorn"),salt=zone("salt"),woods=zone("wood"),
           mangrove=zone("shorewood"),valleys=zone("banks");
struct Canopy {''')
s=once(s,'        if(snow>0){','#include "biomes.h"\n        if(snow>0){')
s=once(s,'sand=arid*(1-.84f*grass);','sand=arid*(1-.45f*grass);')
s=once(s,'.54f*gravel*dry','.33f*gravel*dry*cover.sand')
# The runtime stores the autumn base. The other three seasonal exports are
# separate artwork, not game tiles. Drop dead calculations for this pass.
s=s[:s.index('    RGB spring=c')]+s[s.index('    float maple='):]
s=s[:s.index('    float chill=')]+'''    year[2]=autumn;
}
#endif
'''+s[s.index('#include "footprint.h"'):]
(z/'atlas.h').write_text(s)
v=Path('tools/map-512/world.cpp').read_text()
v=once(v,'build/m512/raw/','build/m548/raw/')
v=once(v,'||((n/14<2||n%14<2)!=(W==17472))','')
v=once(v,'for(int k=0;k<7;k++)','for(int k=0;k<min(3,max(1,atoi(getenv("MAP_JOBS")?getenv("MAP_JOBS"):"1")));k++)')
(z/'render.cpp').write_text(v)
subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548','-DSURVEY="atlas.h"',str(z/'render.cpp'),'-o',str(z/'draw')],check=True)

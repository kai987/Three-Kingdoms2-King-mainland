"""Re-use the pinned Map 5.48 terrain shader and preserve its material weights."""
import hashlib
from pathlib import Path
import subprocess

out = Path('build/m553')
base = Path('build/m548/atlas.h').read_text()
assert hashlib.sha256(base.encode()).hexdigest() == 'c932f2843ec6bb645573e20fa17e28bcd6a9dbae1bafd066f88d434318ae0142'
base = base[:base.index('// One immutable GIS pixel')] + '#include "phenology.h"\n#endif\n' + base[base.index('#include "footprint.h"'):]
def once(key, replacement):
    global base
    assert base.count(key)==1, key
    base = base.replace(key, replacement)
once('    RGB rgb{};', '    RGB rgb{}; float parcels=0, flankSlope=0;')
once('float rocky=ramp', 'flankSlope=rough; float rocky=ramp')
once('land=join(land,fields,crops);', '''land=join(land,fields,crops);
                    parcels=crops*(1-unit(wild))*(1-bare)*foot.freeLand;''')
once('if(year)seasons(year,rgb,paint,cover,depth,lat,altitude,dry,range,snow,large,pp,v,a,grain);',
     'if(year)phenology(year,rgb,paint,cover,x,y,depth,ridge,face,flankSlope,snow,foot.freeLand,parcels,large,pp,v,a,grain);')
(out/'atlas.h').write_text(base)
subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548',
                '-Itools/map-553','-Ibuild/m553','tools/map-553/draw.cpp','-o',str(out/'draw')],check=True)

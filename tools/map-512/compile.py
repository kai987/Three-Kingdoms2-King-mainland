"""Build native and expanded variants from one world-space landscape program."""
from pathlib import Path
import subprocess
t,z=Path('tools/map-512'),Path('build/m512')
(z/'raw').mkdir(exist_ok=True,parents=True)
src=Path('tools/map-500-world/paint.cpp').read_text()
def once(s,key,val):
    assert s.count(key)==1,key
    return s.replace(key,val)
for name in ('canopy','seasons'):
    src=once(src,f'#include "../map-506/{name}.h"',Path(f'tools/map-506/{name}.h').read_text())
src=once(src,'struct Region {','#include "footprint.h"\nstruct Region {')
src=once(src,'float height=band(elevation,x,y);','''Footprint foot(x,y,depth,g.get(slope),pp,v,a,b);
    float height=band(elevation,x,y);''')
src=once(src,'if(depth<.85f||pool>0)','if(depth<1.25f||pool>0)')
src=once(src,'if(bare<1){','if(foot.freeLand>0){\n        if(bare<1){')
src=once(src,'float light=clamp((g.get(sun)','}\n        float light=clamp((g.get(sun)')
# Keep unreserved terrain byte identical to the previous drawing.
src=once(src,'if(depth<0&&depth>-98&&soil>0)','if(foot.freeLand>0&&depth<0&&depth>-98&&soil>0)')
start=src.index('    }\n    RGB ground=rgb;')
stop=src.index('    if(pool>0)rgb=',start)
src=src[:start]+'''        if(foot.freeLand<1){
            RGB low=foot.understory(paint,depth,dry,snow,pp,v,a,b,grain,tint);
            // Grow a broken fringe of low shrubs behind the grasses.
            float trees=ramp(0.10f,.55f,foot.freeLand)*ramp(.94f,.52f,foot.freeLand)
                      *unit(.7f+v+a+.6f*pp)*soil;
            if(trees>0)low=mix(low,cover.stand(paint,.92f)+tint,trees*.87f);
            rgb=mix(low,rgb,foot.freeLand);
        }
    }
    RGB ground=rgb;
#include "banks.h"
'''+src[stop:]
for variant in ['core','rim']:
    s=src
    if variant=='rim':
        # The 5.10 outer survey includes a strip of native pixels on both seams.
        for root in ('m50w','m506','m426'):s=s.replace('build/'+root+'/','build/m510/')
        s=once(s,'W=14976,H=14400','W=17472,H=16800')
        s=once(s,'Sample(int x,int y){','Sample(int x,int y){x+=4992;y+=4800;')
        s=once(s,'band(const float *src,int x,int y){','band(const float *src,int x,int y){x+=4992;y+=4800;')
    else:
        s=once(s,'build/m506/shore.raw','build/m511/shore.raw')
    (z/(variant+'.h')).write_text(s)
    subprocess.run(['clang++','-std=c++17','-ffp-contract=off','-O3','-Wall','-Wextra','-I'+str(z),'-I'+str(t),'-DSURVEY="'+variant+'.h"',str(t/'world.cpp'),'-o',str(z/variant)],check=True)

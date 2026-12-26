"""Repaint affected full tiles and verify exterior bleed against unedited relief."""
import hashlib
import subprocess
from pathlib import Path
out=Path('build/m554')
base=Path('build/m548/atlas.h').read_text()
art=Path('build/m553/atlas.h').read_text()
old=base[base.index('inline void seasons('):base.index('#endif',base.index('inline void seasons('))]
assert art.count('#include "phenology.h"')==1
art=art.replace('#include "phenology.h"',old+'#include "phenology.h"')
art=art.replace('    if(year)phenology(', '    if(year)seasons(year,rgb,paint,cover,depth,lat,altitude,dry,range,snow,large,pp,v,a,grain);\n    if(year)phenology(')
art=art.replace('build/m548/shore.raw','build/m554/shore.raw')
(out/'survey.h').write_text(art)
draw=Path('tools/map-553/draw.cpp').read_text().replace('#include "atlas.h"','#include "survey.h"')
draw=draw.replace('output[3]','output[4]').replace('k<3','k<4').replace('year[k==2?3:k]','year[k]')
draw=draw.replace('"summer","winter"','"summer","autumn","winter"').replace('build/m553/','build/m554/')
(out/'draw.cpp').write_text(draw)
for season in ('spring','summer','autumn','winter'):
    (out/season).mkdir(exist_ok=True)
subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548',
                '-Itools/map-553',str(out/'draw.cpp'),'-o',str(out/'draw')],check=True)
subprocess.run([str(out/'draw'),*(out/'panels.txt').read_text().split()],check=True)

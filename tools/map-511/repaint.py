"""Keep Map 5.06 paint coordinates and input bands. Regenerate only the affected panels."""
from pathlib import Path
import json,subprocess
z=Path('build/m511')
s=Path('tools/map-500-world/paint.cpp').read_text().replace('build/m506/shore.raw','build/m511/shore.raw')
s=s.replace('#include "../map-506/canopy.h"',Path('tools/map-506/canopy.h').read_text())
s=s.replace('#include "../map-506/seasons.h"',Path('tools/map-506/seasons.h').read_text())
(z/'paint.cpp').write_text(s)
s=Path('tools/map-506/world.cpp').read_text().replace('../map-500-world/paint.cpp','paint.cpp')
s=s.replace('dest+names[q]+"/raw/eqc-"','string("build/m511/")+names[q]+"-eqc-"')
(z/'world.cpp').write_text(s)
subprocess.run(['clang++','-O3','-std=c++17','-ffp-contract=off','-Wall','-Wextra',str(z/'world.cpp'),'-o',str(z/'world')],check=True)
subprocess.run([str(z/'world'),*map(str,json.loads((z/'panels.json').read_text()))],check=True)

"""Update the district table alone. Check the complete compiler separately."""
import sys
from common import *
sys.path.insert(0,'game')
from gis_districts import compile_districts
p=Path('game/map-administration.js')
old=loadjs(p,'GameMapAdministration')
s=compile_districts()
assert np.array_equal(unpack(s['frontier'],(900,936)),np.fromfile(build/'expected.bin','u1').reshape(900,936))
old['survey']=s
p.write_text('globalThis.GameMapAdministration='+json.dumps(old,ensure_ascii=False,separators=(',',':'))+';\n')
print(len(s['frontier']),len(s['divisions']),p.stat().st_size)

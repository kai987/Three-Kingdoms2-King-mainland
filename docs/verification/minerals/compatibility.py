"""Reconstitute the pre-extension battle pack and check the newly reachable regions."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0, 'source')
from remake import battle_survey

data = json.loads(Path('game/config/battle-survey.json').read_text())
extra = set('zhouhu ujjain paithan vijayapuri merv khwarazm sogd kangju dayuan'.split())
assert len(data['dates']) == 30
for date, opening in data['dates'].items():
    assert extra <= opening.keys()
    for key in sorted(extra):
        idx = opening.pop(key)
        assert 335 <= idx < 344
        terrain = data['boards'][idx][0]
        assert len(data['tiles'][terrain][1]) == 31*19
        battle_survey.field('gis-'+str(idx))
for key, *_ in data['boards'][335:]:
    data['tiles'].pop(key)
del data['boards'][335:]
assert len(data['tiles']) == 240
original = json.dumps(data, separators=(',',':'))+'\n'
digest = sha256(original.encode()).hexdigest()
assert digest == 'b4d0184e83858a8e0e4cbf7205f42e7b781c9727c95a58c2738167b1074b4957'
print(30*len(extra), 'new regional bindings, 335 unchanged boards, baseline', digest)

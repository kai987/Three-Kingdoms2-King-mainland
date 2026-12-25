"""Compare every shot with the pre-index direction and screening rules."""
import random
from remake import siege

def reference(units, piece, enemies, reach):
    probes = 0
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for distance in range(1, reach + 1):
            x, y = piece['x'] + dx * distance, piece['y'] + dy * distance
            for unit in units:
                probes += 1
                if siege._live(unit) and unit['x'] == x and unit['y'] == y:
                    if unit in enemies and distance >= 2:
                        return unit, probes
                    break
            else:
                continue
            break
    return None, probes

class Units(list):
    visits = 0
    def __iter__(self):
        for unit in super().__iter__():
            self.visits += 1
            yield unit

rng = random.Random(2026)
before = after = 0
for i in range(4096):
    cells = rng.sample(range(256), rng.randrange(4, 23))
    units = [dict(x=n % 16, y=n // 16, kind='infantry', troops=10, withdrawn=False) for n in cells]
    units[0]['kind'] = 'archer'
    units[1].update(kind='general', health=i % 5)
    units[2]['withdrawn'] = i % 3 == 0
    units[3]['troops'] = i % 2
    enemies = [u for u in units[1::2] if siege._live(u)]
    reach = 4 + i % 4
    expected, cost = reference(units, units[0], enemies, reach)
    measured = Units(units)
    assert siege._ray_target({'units': measured}, units[0], enemies, reach) is expected
    assert measured.visits <= len(units)
    before += cost
    after += measured.visits
print('Seed 2026, 4096 matching targets, unit visits', before, '->', after)

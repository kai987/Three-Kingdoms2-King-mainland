"""Reconstruct the appearance slots without changing the family's selection logic."""

from pathlib import Path
from collections import Counter
import json, random
from remake import family_portraits as fp

d = Path('docs/verification/art36')
b = Path('build/art36')


def save(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False, indent=1) + '\n')


def read(p):
    return json.loads(Path(p).read_text())


def slot(n):
    if n <= 96:
        i = (n - 33) // 2
        return list(fp._PAIRS[i // 2]), 'dominant' if i % 2 else 'balanced', 2
    q = (n - 97) // 2
    if q < 60 or 96 <= q < 111:
        i, pos = divmod(q, 4) if q < 60 else (q - 96, 4)
        pair = next(k for k, v in fp._DUOS.items() if v == i)
        styles = [k for k in fp._PALETTE if k in pair]
        if pos in (2, 4):
            styles.reverse()
        return styles, ['balanced', 'dominant', 'dominant', 'strong', 'strong'][pos], 2
    if q < 95:
        styles = next(k for k, v in fp._MULTI.items() if v == q)
        return [k for k in fp._PALETTE if k in styles], 'balanced', len(styles)
    if q in (95, 131):
        return ['steppe'], 'regional', 4 if q == 95 else 3
    area, level = divmod(q - 111, 4)
    return (
        [list(fp._REGIONAL)[area]],
        ['balanced', 'dominant', 'regional', 'regional'][level],
        [2, 2, 3, 4][level],
    )


def zone(x, y):
    return ('L' if x <= -10 else 'R' if x >= 10 else 'F') + (
        'U' if abs(x) >= 10 and y >= 10 else ''
    )


def build():
    rng = random.Random(360328)
    officers = read('docs/verification/turn25/officers.json')
    counts = Counter(4 if v[0] == 1 else v[0] for v in officers.values())
    assert len(officers) == 1245 and [counts[j] for j in (0, 2, 3, 4, 5)] == [68, 75, 272, 549, 281]
    conf = read('docs/verification/art31/selected.json')
    pool = []
    for key, (_, _, x, y, h, _) in conf.items():
        if not key.startswith('local-'):
            continue
        _, g, idx = key.split('-')
        sex = int(int(idx) not in dict(fp.WEIGHTS[g][0]))
        style = fp._STYLE[fp._LOOKUP[g]]
        pool.append((key, style, sex, zone(x, y), x, y))
    entries = {}
    used = Counter()
    for sex in (0, 1):
        dirs = ['LU'] * 9 + ['RU'] * 10 + ['L'] * 36 + ['F'] * 72 + ['R'] * 37
        rng.shuffle(dirs)
        for n in range(33 + sex, 361, 2):
            styles, share, arity = slot(n)
            side = dirs.pop()
            primary = styles[0] if share != 'balanced' else rng.choice(styles)

            def score(entry):
                key, st, s, z, x, y = entry
                want = 12.7 if z.endswith('U') else -5 if z == 'F' else 1
                return (
                    (
                        0
                        if st == primary
                        else (
                            6
                            if st in styles
                            else 28 if primary != 'han' else 5 if st == 'east' else 13
                        )
                    )
                    + used[key] * 13
                    + abs(y - want) * 0.72
                    + abs(abs(x) - (3 if side == 'F' else 17)) * 0.4
                    + rng.random() * 4
                )

            ref = min(
                [r for r in pool if r[2] == sex and r[3] == side and (side != 'F' or r[5] < -1.2)],
                key=score,
            )
            used[ref[0]] += 1
            entries[n] = dict(
                styles=styles, share=share, arity=arity, sex=sex, direction=side, ref=ref[0]
            )
    save(d / 'slots.json', dict(sorted(entries.items())))
    pages = {f'k{i//12+1:03}': list(range(i + 33, min(i + 45, 361))) for i in range(0, 328, 12)}
    save(d / 'first.json', pages)


if __name__ == '__main__':
    build()

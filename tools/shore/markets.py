"""Compare dry neighbours for every dated grid with the v12 market register."""
from pathlib import Path
import json
from remake import market_borders
from terrain import OUT, read


def cells(runs):
    return {n for start,end in runs for n in range(start,end)}


def register():
    atlas = read('survey')
    fresh = json.loads((OUT/'interfaces.json').read_text())['shapes']
    wet = cells(atlas['wet'])
    memo = {}
    rows = ['opening\tprior\tcurrent\tadded']
    for stamp,edition in sorted(atlas['dates'].items()):
        labels = {}
        for site,idx in edition.items():
            if idx not in memo:
                memo[idx] = cells(fresh.get(str(idx),atlas['shapes'][idx])[2])-wet
            labels.update(dict.fromkeys(memo[idx],site))
        pairs = set()
        for n,a in labels.items():
            for step in (1092,1):
                if step==1 and n%1092==1091:
                    continue
                b = labels.get(n+step)
                if b and b!=a:
                    pairs.add(tuple(sorted((a,b))))
        old = {pair for pair in market_borders.SHARED if market_borders.adjacent(int(stamp),*pair)}
        assert not old-pairs and pairs-old=={('gaya','mokji')}, (stamp,old^pairs)
        rows.append(f'{stamp}\t{len(old)}\t{len(pairs)}\tgaya,mokji')
    assert len(rows)==31
    (OUT/'markets.tsv').write_text('\n'.join(rows)+'\n')


if __name__ == '__main__':
    register()

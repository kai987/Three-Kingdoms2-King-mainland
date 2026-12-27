"""Replay a flagged case and attribute actual bills to payers and recipients."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys
from unittest.mock import patch

from remake import payroll
import run


def replay(root, case, seed, arm, *, final=False):
    rows, bills = [], []
    old = payroll.pay_city
    sample = run.sample

    def payments(state,city,previous,shortfalls):
        receipts = old(state,city,previous,shortfalls)
        balance = Counter()
        families = state.extension['households']
        for k,r in receipts.items():
            kind = ('child' if k in families['children'] else 'spouse' if k in families.get('matches',{})
                    else 'officer' if type(k) is int else 'clerk')
            balance[kind] += 1
            if r['gold']>r['gold_paid'] or r['grain']>r['grain_paid']:
                balance[kind+'Short'] += 1
                balance['gold'] += r['gold']-r['gold_paid']
                balance['grain'] += r['grain']-r['grain_paid']
        if balance['gold'] or balance['grain']:
            bills.append([state.turn,city.id,city.owner,dict(balance)])
        return receipts

    def detail(game,billed):
        result = sample(game,billed)
        n, key = result['peak']
        state = game.state
        c = state.cities[key]
        match = state.extension['households'].get('matches',{})
        ids = c.roster.officer_ids
        rows.append([state.turn,c.owner,key,n,result['realms'][c.owner][0],
                     sum(type(i) is int for i in ids),sum(i in match for i in ids),c.gold,c.grain])
        return result

    dst=root/('final-traces' if final else 'traces')
    with patch.object(payroll,'pay_city',payments), patch.object(run,'sample',detail):
        assert not run.run(dst,case,seed,arm)
    path=Path(str(seed))/str(arm)/(case+'.json.gz')
    content = gzip.decompress((dst/path).read_bytes())
    expected = root/'observe'/path
    if final and (root/'native'/path).exists():
        expected = root/'native'/path
    assert content == gzip.decompress(expected.read_bytes())
    record = dict(case=case,seed=seed,arm=arm,verified=sha256(content).hexdigest(),peaks=rows,shortfalls=bills)
    blob=json.dumps(record,sort_keys=True,separators=(',',':')).encode()
    (dst/f'{case}-{seed}-{arm}.json.gz').write_bytes(gzip.compress(blob,mtime=0))


if __name__ == '__main__':
    replay(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),final='--final' in sys.argv)

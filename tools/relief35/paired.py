"""Check that native single-leg memoization preserves full 180-turn campaign receipts."""
from pathlib import Path
import sys
from replay import complete

# Includes an interrupted emergency sale, an unbroken run and both priority dates.
SAMPLES = (('210-11',20810),('207-09',18402))


def compare(root):
    for name, source in [('live','settled'), ('live-cash','emergency')]:
        for case,seed in SAMPLES:
            path = Path('budget')/str(seed)/'24'/(case+'.json.gz')
            actual = complete(root/name/path)
            folders = ('retry/liquidation','liquidation') if source=='emergency' else ('settled','raw')
            prior = next(d for f in folders if (d:=complete(root/f/path)))
            assert actual and not any(r['bill'].get('grain',0)-r['bill'].get('grain_paid',0)
                                      for r in prior['rows'])
            for a,b in zip(actual['rows'],prior['rows']):
                a.pop('cpu')
                b.pop('cpu')
                assert a==b,(case, seed, a['date'],[k for k in a if a[k]!=b[k]])
            assert actual==prior
            print('Matched',name,case,seed,actual['save'],flush=True)


if __name__=='__main__':
    compare(Path(sys.argv[1]))

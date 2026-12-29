"""Attribute observed changes to named cities after the trial. No effect on admission."""
import gzip
import json
from pathlib import Path
import sys

sys.path.insert(0, 'tools/population-balance')
import run
from remake import payroll, grain_market

ROOT = Path('docs/verification/winter-supply')
PLAN = json.loads((ROOT/'plan.json').read_text())


def probe(which, case, seed, dest):
    active = which=='new'
    run.PLAN['override']['realm_support'] = True
    if active:
        run.PLAN['override']['winter_supply'] = True
    original = payroll.pay_city
    events = []

    def observe(state, city, *args):
        before = city.gold
        rows = original(state,city,*args)
        gold, grain = [sum(r[f]-r[f+'_paid'] for r in rows.values()) for f in ('gold','grain')]
        if gold or grain:
            events.append(dict(turn=state.turn, year=state.year, month=state.month, city=city.id,
                owner=city.owner, holdings=sum(c.owner==city.owner for c in state.cities.values()),
                roster=len(city.roster.officer_ids), payees=len(rows),
                due=sum(r['gold'] for r in rows.values()),cash=before,goldGap=gold,grainGap=grain,
                market=grain_market.row(state,city.id)['stock'],
                debt=state.extension['taxation']['cities'][city.id]['flow']['due']))
        return rows

    payroll.pay_city = observe
    dst = Path('build/s27/shortfalls')/which
    assert not run.run(dst,case,seed,23)
    f = Path(str(seed))/'23'/(case+'.json.gz')
    ref = json.load(gzip.open((ROOT/'raw/4' if active else Path(PLAN['reuse']))/f))
    for row in ref['rows']:
        del row['winter' if active else 'support']
    assert ref==json.load(gzip.open(dst/f))
    dest.mkdir(exist_ok=True,parents=True)
    (dest/f'{which}-{case}-{seed}.json.gz').write_bytes(gzip.compress(json.dumps(events).encode(),mtime=0))


if __name__=='__main__':
    which,case,seed,dest=sys.argv[1:]
    assert which in ('new','old')
    probe(which,case,int(seed),Path(dest))

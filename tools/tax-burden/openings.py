"""Extract real views without issuing any end-turn command."""
import json
from pathlib import Path

from remake import industry, payroll, public_granary
from remake.session import CampaignSession

ROOT = Path('docs/production-trade/tax-burden')
plan = json.loads((ROOT/'plan.json').read_text())
trial = json.loads(Path(plan['trial']).read_text())
options = json.loads(Path(plan['rules']).read_text()) | trial['options'] | trial['change']
reference = json.loads(Path(plan['reference']).read_text())['starts']
data = []
for date in plan['dates']:
    session = CampaignSession([Path('game/data/campaigns')/(date+'.json')], record_journal=False)
    session.command('new', options, 0)
    game = session.game
    s = game.state
    saved = session.export_save(compact=True)
    v = session.view()['catalog']
    seats = public_granary.headquarters(game, s)
    names = {f['id']:f['name'] for f in v['factions']}
    goods = industry.pool(s)
    holds = industry.incoming(goods)
    owners = {k:c.owner for k,c in s.cities.items() if c.owner!='neutral'}
    base = reference[date+'-1']
    assert owners.keys()==base.keys(), (date, owners.keys() ^ base.keys())
    for k,owner in sorted(owners.items()):
        city = s.cities[k]
        d = v['city_development']['cities'][k]
        a = v['city_agriculture'][k]['fields']
        m = v['city_food'][k]
        l = v['city_labor'][k]
        r = d['revenue']
        b = v['city_grain_balance'][k]
        split = d.get('farm_output',{})
        assert [city.gold, d['income']['gold']]==base[k]
        assert r['households']+r['tax']==d['income']['gold']
        assert l['free']+sum(l['jobs'].values())==l['limit']
        assert b['production']==m['grain']+m['meat']+m['fish']-m['retained']
        # No opening estate harvest. Do not guess its cereal share after food processing.
        assert not split.get('public') and not split.get('retained'), (date,k,split)
        data.append(dict(date=date,key=k,name=game.catalog.map_cities[k]['name'],owner=owner,
                         faction=names[owner],silkRoom=industry.room(goods,k,'silk',holds),
                         population=d['population'],control=d['governance'],efficiency=d['tax_rate'],
                         area=a['crop_worked'],pasture=a['grazed'],cash=city.gold,stock=city.grain,
                         room=public_granary.room(game,s,city,seats),house=r['households'],market=r['tax'],
                         grain=m['grain'],meat=m['meat']-m['retained'],fish=m['fish'],
                         home=b['civilian'],army=b['upkeep'],free=l['free'],occupied=sum(l['jobs'].values()),
                         wages=payroll.monthly_due(s,city)['gold'],silk=industry.PRICE['silk'],estate=0))
    assert saved==session.export_save(compact=True)
    print(date,len(owners),'matched, unchanged save')
print('total',len(data))
out = Path('build/tax-burden')
out.mkdir(parents=True,exist_ok=True)
(out/'openings.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',',':'))+'\n')

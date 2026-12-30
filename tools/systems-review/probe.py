"""Read-only audit. Each probe creates a new in-memory campaign without touching saves."""
from collections import Counter
from pathlib import Path
import json
import subprocess
from unittest.mock import patch

from remake import (agriculture, food, food_trade, grain_flow, grain_units, industry,
                    merchandise, public_granary, shipyards, strategy)
from remake.session import CampaignSession

PLAN = json.loads(Path('docs/verification/systems-review/plan.json').read_text())
TAX = json.loads(Path('docs/verification/tax-long/plan.json').read_text())
RULES = json.loads(Path(TAX['rules']).read_text()) | TAX['options']


def start():
    ss = CampaignSession([Path('game/data/campaigns/234-02.json')], record_journal=False)
    ss.command('new', dict(RULES, seed=PLAN['seed'], taxation=5, fiscal_balance=4, faction='shu'), 0)
    g = ss.game
    s = g.state
    return ss, g, s, industry.pool(s), s.cities['shujun'], s.cities['guanghan']


def quote(g,s,p,a,b):
    with grain_units.using(s), agriculture.reading_duty(g,s):
        return merchandise.quotes(g,s,p,b,a,'grain',1,industry.incoming(p),barter=False)[0]


def warehouse(hq):
    ss,g,s,p,a,b = start()
    if hq:
        a,b = b,a
    cap = public_granary.capacity(g,s,b)
    b.grain = cap
    public_granary.reconcile(g,s)
    public_granary.validate(g,s)
    q = quote(g,s,p,a,b)
    ss.command('strategy',dict(city=b.id,action='industry',op='buy',bid=q,escort=False,aid=''),ss.revision)
    g = ss.game
    s = g.state
    b = s.cities[b.id]
    p = industry.pool(s)
    assert len(p['orders']) == 1
    item = p['orders'][0]
    sample = dict(player=s.player,cities={b.id:dict(grain=b.grain,owner=b.owner)},
                  extension={strategy.KEY:dict(industry=dict(orders=[item]))})
    js = """
const m=require('./game/map-grain.js'), game=JSON.parse(require('fs').readFileSync(0,'utf8'));
const active=Object.keys(game.cities).map(id=>({id}));
const inbound=convoys=>m.prepare({active,game,catalog:{logistics:{convoys}}}).rows[0].inbound;
const team={id:1,owner:'shu',target:active[0].id,cargo:{grain:100}};
console.log(JSON.stringify([inbound([]),inbound([team])]));
"""
    map_counts = json.loads(subprocess.check_output(['node','-e',js],input=json.dumps(sample).encode()))
    answer = dict(city=b.id,limit=cap,initial=b.grain,order=json.loads(json.dumps(item['cargo'][0])),mapAloneAndWith100Convoy=map_counts)
    with grain_units.using(s):
        answer['harvestAccepted'] = public_granary.credit_crop(g,s,b,100,public_granary.headquarters(g,s))
        for n in range(2):
            merchandise.advance(g,s,p)
        assert len(p['archive']) == 1 and not p['orders']
        public_granary.reconcile(g,s)
        answer.update(final=b.grain,settlements=len(p['archive']),validation='ok')
        try:
            public_granary.validate(g,s)
        except ValueError as e:
            answer['validation'] = str(e)
    return answer


def refund():
    ss,g,s,p,a,b = start()
    a.grain,a.gold,b.grain,b.gold = 50000,20000,0,0
    counts = Counter(c.owner for c in s.cities.values())
    def balances():
        return [a.grain,a.gold,b.grain,b.gold,p['carrier']]
    out = dict(start=balances())
    for _ in range(2):
        grain_flow.dispatch(g,s,p,counts,{a.id:3},{b.id:(2000,500,0)})
    out.update(orders=len(p['orders']),depart=balances())
    o, = p['orders']
    out.update(fee=o['cargo'][0]['fee'])
    with agriculture.reading_duty(g,s):
        assert merchandise.turn_back(g,s,o)
    for _ in range(2):
        merchandise.advance(g,s,p)
    out.update(returned=balances(),settlements=len(p['archive']))
    return out


def products():
    ss,g,s,p,a,b = start()
    row = s.extension[food.FIELD]['cities'][a.id]
    row['herd'] += 30
    offers = food_trade.offers(g,s,a.id,'livestock',1,'sell')
    long = [q for q in offers if len(q['cargo'][0]['legs'])>1]
    q = next(q for q in long if q['target']=='hanzhong')
    dest = s.cities[q['target']]
    before = [a.gold,dest.gold,row['herd']]
    food_trade.dispatch(s,q,a)
    return dict(count=len(offers),multi=len(long),sample=q,before=before,
                after=[a.gold,dest.gold,row['herd']],recipient=dest.owner)


def patrol():
    ss,g,s,p,a,b = start()
    routes = g._known_routes(s)
    lane = next(r for r in strategy.lanes(g,s,routes).values() if r['mode']=='river'
                and s.cities[r['from']].owner=='shu' and s.cities[r['from']].roster.officer_ids
                and s.cities[r['to']].owner=='shu')
    a,b = (s.cities[lane[k]] for k in ('from','to'))
    council = s.extension[strategy.KEY]
    f = strategy._new_fleet(s,a.owner,a.roster.officer_ids[0],'barge')
    f.update(base=a.id,crew=shipyards.CREW,sealed=False,route=lane['id'],target=b.id,
             enemy=b.owner,mission='patrol',remaining=0)
    council['fleets']['audit'] = f
    a.grain = 0
    shipyards.navy(g,s,council,routes)
    with agriculture.reading_duty(g,s):
        benefit = merchandise.patrolled(g,s,a.owner,lane['id'])
    out = dict(route=lane['id'],cost=strategy.HULLS[f['hull']][3],reports=council['reports'][-1:],
               patrol=benefit,grain=a.grain)
    f.update(mission='escort',remaining=2)
    a.grain,b.grain = 32,500
    shipyards.navy(g,s,council,routes)
    out['first'] = [a.grain,b.grain,f['remaining']]
    a.grain += 8800
    shipyards.navy(g,s,council,routes)
    out['second'] = [a.grain,b.grain,f['remaining']]
    return out


def wind():
    ss,g,s,p,a,b = start()
    routes = g._known_routes(s)
    lane = next(r for r in routes if r['id']=='liaodong:donglai:sea')
    def read(r):
        with patch.object(g,'_known_routes',return_value=[r]), agriculture.reading_duty(g,s):
            graph = merchandise.graph(g,s,s.cities[lane['from']].owner,'grain')
            return {key[0]:round(float(leg.days),3) for key,leg in graph.edges.items() if key[1]==lane['id']}
    reverse = {**lane,'from':lane['to'],'to':lane['from'],'geo':lane['geo'][::-1],
               'draw':[dict(d,points=d['points'][::-1]) for d in lane['draw'][::-1]]}
    if 'inland_days' in lane:
        reverse['inland_days']=lane['inland_days'][::-1]
    return dict(original=read(lane),reversed=read(reverse),route=lane['id'],month=s.month,sea=lane['sea_km'])



def complete_turn(hq):
    ss,g,s,p,a,b = start()
    if not hq:
        a,b=b,a
    a.grain = cap = public_granary.capacity(g,s,a)
    result = dict(target=a.id,capacity=cap)
    for i in range(4):
        s=ss.game.state
        with grain_units.using(s),agriculture.reading_duty(ss.game,s):
            p=industry.pool(s)
            q=merchandise.quotes(ss.game,s,p,s.cities[a.id],s.cities[b.id],'grain',3,industry.incoming(p),barter=False)[0]
        ss.command('strategy',dict(city=a.id,action='industry',op='buy',bid=q,escort=False,aid=''),ss.revision)
    def snapshot():
        s=ss.game.state
        return [s.turn,s.phase,s.cities[a.id].grain,len(industry.pool(s)['orders'])]
    result['ordered']=snapshot()
    for label in ['start','finish']:
        data=ss.export_save(compact=True)
        ss.load_save(data,ss.revision)
        result[label+'Reload']=ss.export_save(compact=True)==data
        if label=='start':
            ss.command('end_turn',{},ss.revision)
            ss.command('ai',dict(turn=ss.game.state.turn),ss.revision)
            if ss.game.state.phase=='arrivals':
                ss.command('arrivals',{},ss.revision)
    result['closed']=snapshot()
    result['deliveries'] = len([o for o in industry.pool(ss.game.state)['archive'] if o['target']==a.id and o['source']==b.id])
    return result


def family():
    from remake import (civil_staff, households, specialists, strategy_districts, succession)
    from remake.campaign import Catalog, Campaign
    from remake.errors import GameError
    g = Campaign(Catalog(Path('game/data/campaigns/208-10.json')))
    g.command('new',dict(seed=PLAN['seed'], faction='wei', households=True),0)
    g.command('strategy',dict(action='marry',city='wei',first=520,second=815),g.revision)
    s = g.state
    pool = s.extension[households.FIELD]
    # Same pre-opening fixture as test_remake_households. Skip the wait, keep real enlistment.
    pool['month'] -= 1
    pool['couples'][0]['start'] -= 225
    with patch.object(households,'_age',return_value=30),patch.object(civil_staff,'_seed',return_value=1):
        households.settle(g,s)
    key, = pool['children']
    pool['children'][key]['birth'] -= 216
    pool['month'] -= 1
    households.settle(g,s)
    households.settle(g,s)
    # Commit through the campaign transaction so equipment and roster indices catch up.
    g.command('strategy',dict(city='wei',action='delegate',automatic=True,military=True,
                              personnel=True,development='balanced'),g.revision)
    g.load_save(g.export_save(),g.revision)
    s = g.state
    c = s.cities['wei']
    scores=specialists.choices(s,specialists.available(g,s,c.owner))
    out = dict(id=key,roster=c.roster.officer_ids.count(key),health=s.officers[key].health,
               succession=succession.family_priorities(s,520,[key]),
               jobs=[k for k,v in scores.items() if key in dict(v)])
    for i in [key,520]:
        row = dict(owner=c.owner,members=[c.id],policy='guard',grain=0,reserve=0,objective='',leader=i)
        try:
            shipyards.captain(s,c,{},i,g._march_ids(s))
            captain = True
        except GameError:
            captain = False
        out[str(i)] = dict(district=strategy_districts.valid_row(s,c.id,row),captain=captain)
    return out


def local_sales():
    from remake import city_revenue
    ss,g,s,p,a,b = start()
    r=p['towns'][a.id]
    r.update(auto=True,stock={'silk':4})
    ordinary=city_revenue.choices(s,a,automated=True)
    raised=city_revenue.fund_shortfall(s,a,500)
    return dict(stock=4,normal=ordinary,forPay=raised,remaining=r['stock'],reserve=industry.policy(r,'silk')['reserve'])


def diplomacy_flow():
    from remake import diplomacy, command_books
    ss,g,s,p,a,b = start()
    data = diplomacy.view(g,s)
    lookup={c['id']:c['envoys'][0]['id'] for c in data['cities'] if c['envoys']}
    offers=[q for t in data['targets'] for q in t.get('trade',[]) if q['resource']=='grain' and q['direction']=='buy' and q['city'] in lookup]
    with grain_units.using(s),agriculture.reading_duty(g,s):
        holds=industry.incoming(p)
        for q in offers:
            a,b=s.cities[q['partner_city']],s.cities[q['city']]
            qs=merchandise.quotes(g,s,p,b,a,'grain',1,holds,barter=False)
            if qs and qs[0]['days']>10:
                break
        else:
            raise AssertionError('no comparable grain quotes')
    order=dict(action='trade',city=b.id,envoy=lookup[b.id],target=a.owner,resource='grain',
               direction='buy',partner_city=a.id,rate=q['rate'],batches=1)
    def values():
        s=ss.game.state
        return [s.turn,s.cities[b.id].grain,s.cities[a.id].grain,command_books.remaining(s,'shu'),len(industry.pool(s)['orders'])]
    out=dict(counter=q,bid=qs[0],initial=values(),cityNames=[g.catalog.map_cities[c.id]['name'] for c in (a,b)])
    ss.command('diplomacy',order,ss.revision)
    out['instant']=values()
    s=ss.game.state
    second=quote(ss.game,s,industry.pool(s),s.cities[a.id],s.cities[b.id])
    ss.command('strategy',dict(city=b.id,action='industry',op='buy',bid=second,escort=False,aid=''),ss.revision)
    out.update(ordered=values(),actual=second)
    return out

def reserved():
    from remake import strategic_granary as granary
    ss,g,s,p,a,b=start()
    a.grain=2500
    ss.command(granary.COMMAND,dict(action='hold',city=a.id,amount=a.grain),ss.revision)
    def values():
        s=ss.game.state
        c=s.cities[a.id]
        return [c.grain,granary.available(s,c),granary.reserve_grain(s,c)]
    s=ss.game.state
    out=dict(held=values())
    q=quote(ss.game,s,industry.pool(s),s.cities[a.id],s.cities[b.id])
    ss.command('strategy',dict(city=b.id,action='industry',op='buy',bid=q,escort=False,aid=''),ss.revision)
    out.update(shipped=values(),order=q)
    return out


if __name__ == '__main__':
    for name,probe in [('regional',lambda:warehouse(False)),('headquarters',lambda:warehouse(True)),
                       ('return',refund),('products',products),('fleet',patrol),('wind',wind),
                       ('hqTurn',lambda:complete_turn(True)),('regionalTurn',lambda:complete_turn(False)),
                       ('family',family),('service',local_sales),('trade',diplomacy_flow),('reserved',reserved)]:
        print(json.dumps({name:probe()},ensure_ascii=False,sort_keys=True),flush=True)

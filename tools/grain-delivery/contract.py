"""One comparable purchase from each desk on the same turn. Then isolate movement."""
import json
from pathlib import Path
from observe import plan, rules, options, CampaignSession, industry
from remake import agriculture, command_books, diplomacy, grain_units, merchandise


def sample(arm):
    ss = CampaignSession([Path('game/data/campaigns/234-02.json')], record_journal=False)
    args = dict(rules | options, seed=plan['seed'], faction='shu', taxation=5, fiscal_balance=4)
    if arm:
        args[plan['field']] = arm
    ss.command('new', args, 0)
    src, dst = 'shan', 'badong'

    def read():
        state = ss.game.state
        a, b = state.cities[src], state.cities[dst]
        pool = industry.pool(state)
        return dict(buyer=[b.grain,b.gold], seller=[a.grain,a.gold],
                    books=command_books.remaining(state,'shu'), open=len(pool['orders']),
                    closed=len(pool['archive']), freight=pool['carrier'])

    def bid():
        g, s = ss.game, ss.game.state
        p = industry.pool(s)
        with grain_units.using(s), agriculture.reading_duty(g,s):
            offers = merchandise.quotes(g,s,p,s.cities[dst],s.cities[src],'grain',1,
                                        industry.incoming(p),barter=False)
        return min(offers,key=lambda x:(x['fee'],x.get('turns',0),x['days']))

    data = diplomacy.view(ss.game,ss.game.state)
    row = next(o for t in data['targets'] for o in t.get('trade',[]) if o['city']==dst
               and o['partner_city']==src and o['resource']=='grain' and o['direction']=='buy')
    who = next(c['envoys'][0]['id'] for c in data['cities'] if c['id']==dst)
    order = dict(action='trade',city=dst,target=ss.game.state.cities[src].owner,envoy=who,
                 resource='grain',direction='buy',partner_city=src,rate=row['rate'],batches=1)
    if 'shipping' in row:
        order['shipping'] = row['shipping'][0]
    result = dict(arm=arm, initial=read(), diplomacy=row, market=bid())
    ss.command('diplomacy',order,ss.revision)
    result['first'] = read()
    ss.command('strategy',dict(city=dst,action='industry',op='buy',bid=bid(),escort=False,aid=''),ss.revision)
    result['second'] = read()
    saved = ss.export_save(compact=True)
    ss.load_save(saved, ss.revision)
    result['reload'] = saved == ss.export_save(compact=True)
    # No full campaign ticks from here. Hold weather, other costs and sovereignty fixed.
    g, s = ss.game, ss.game.state
    result['movement'] = []
    with grain_units.using(s):
        for _ in range(20):
            merchandise.advance(g,s,industry.pool(s))
            result['movement'].append(read())
            s.turn += 1
    return result


for arm in plan['arms']:
    print(json.dumps(sample(arm),sort_keys=True,separators=(',',':')),flush=True)

"""Reach engagements. One committed encounter per pair and ten-day turn."""
from . import battle_command, regional_hazards

FORMATIONS=('line','linked','wedge')
ORDERS=('volley','board','fire','land')
FIELDS={'formation','order'}


def conditions(state,route,home,target):
    hits=regional_hazards.current(state)
    storm=max((hits.get(c,{}).get(h,0) for c in (home,target)
               for h in ('typhoon','flood','hail','snow')),default=0)
    # Model a seasonal wind with a ten-day shift, without spending campaign RNG.
    wind=((state.turn+state.month//3+sum(map(ord,route['id'])))%3)-1
    if home!=route['from']:
        wind=-wind
    flow=0
    if route['mode']=='river':
        segments=route.get('river_segments') or ()
        if segments and segments[0].get('downstream_from'):
            flow=1 if segments[0]['downstream_from']==home else -1
    return dict(wind=wind,flow=flow,storm=storm)


def exchange(f,opponent,weather,*,support=False):
    """Three engagements, from distant missiles to boarding or landing."""
    wind,flow,storm=(weather[k] for k in ('wind','flow','storm'))
    hull=f['hull']
    order=f.get('order','volley')
    formation=f.get('formation','line')
    range_bonus=int(hull in ('tower','fighter','ocean'))+int(formation=='line')
    melee=int(hull in ('ram','fighter'))+int(formation=='wedge')+flow
    reserve=int(formation=='linked')*2+int(support)*2
    ranged=range_bonus+wind-storm
    if order=='volley':
        ranged+=2
    elif order=='board':
        melee+=3 if opponent else 1
    elif order=='fire':
        linked=opponent and opponent.get('formation')=='linked'
        ranged+= (6 if linked else 4) if wind>0 and not storm else -2
    elif order=='land':
        reserve+=4 if support else -2
    return [ranged,melee,reserve]


def resolve(state,pool,route,key,f,guard,strength,defence,support):
    weather=conditions(state,route,key,f['target'])
    reverse=dict(wind=-weather['wind'],flow=-weather['flow'],storm=weather['storm'])
    a=exchange(f,guard,weather,support=support)
    b=exchange(guard,f,reverse) if guard else [1,0,2]
    delta=[x-y for x,y in zip(a,b)]
    won = battle_command.wins_at_sea(state, f, guard, strength, defence, sum(delta))
    def damage(ship,enemy,lost,wind):
        hit=27 if lost else 8
        if ship['formation']=='linked':
            hit-=4
        if enemy and enemy['order']=='fire' and wind>0 and not weather['storm']:
            hit+=24 if ship['formation']=='linked' else 9
        if ship['order']=='fire' and wind>0:
            hit+=10
        return min(ship['hp'],hit+weather['storm']*2)
    dealt=damage(guard,f,won,weather['wind']) if guard else 0
    taken=damage(f,guard,not won,-weather['wind'])
    f['hp']-=taken
    if guard:
        guard['hp']-=dealt
    won=bool(f['hp'] and (won or guard and not guard['hp']))
    log=pool.setdefault('water_battles',[])
    log.append(dict(turn=state.turn,source=key,target=f['target'],owner=f['owner'],enemy=f['enemy'],
                    weather=weather,stages=delta,won=won,taken=taken,dealt=dealt,
                    order=f['order'],formation=f['formation'],support=support))
    del log[:-16]
    return won


def validate(game,state,pool,valid):
    records=pool.get('water_battles',[])
    valid(type(records) is list and len(records)<=16)
    for r in records:
        valid(type(r) is dict and set(r)=={'turn','source','target','owner','enemy','weather','stages',
                                           'won','taken','dealt','order','formation','support'})
        valid(all(type(r[k]) is str and r[k] in state.cities for k in ('source','target')) and
              all(type(r[k]) is str and r[k] in game.catalog.factions for k in ('owner','enemy')))
        valid(type(r['turn']) is int and 1<=r['turn']<=state.turn and r['order'] in ORDERS and
              r['formation'] in FORMATIONS and type(r['won']) is bool and type(r['support']) is bool)
        valid(all(type(r[k]) is int and 0<=r[k]<=100 for k in ('taken','dealt')))
        valid(type(r['stages']) is list and len(r['stages'])==3 and
              all(type(n) is int and abs(n)<=32 for n in r['stages']))
        w=r['weather']
        valid(type(w) is dict and set(w)=={'wind','flow','storm'} and all(type(n) is int for n in w.values())
              and abs(w['wind'])<=1 and abs(w['flow'])<=1 and 0<=w['storm']<=3)

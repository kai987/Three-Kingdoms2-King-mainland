"""Fort assaults use the encounter clock, existing grain and real wall damage."""
from . import battle_command, battle_supply, seismic_damage

ASSAULTS=('ram','ladder','stone','parley')
DEFENCES=('hold','sally')


def initialize(game,state,battle,row):
    city=battle['target']
    profile=game.catalog.data.get('city_profiles',{}).get(city,{})
    grade={'giant':3,'large':2}.get(profile.get('tier'),1)
    if profile.get('kind')=='frontier_outpost':
        grade=0
    from . import battle_grid
    sheet=battle_grid._field(battle)['survey']
    moat=grade>0 and sheet['tiles'].count('3')>=60
    capacity=max(2,6+grade*3-seismic_damage.wall_loss(state,city)//10)
    from . import public_works
    if public_works.benefit(state, city, 'fort'):
        capacity += 2
    fort='defenders' if any(u['id']==row['fort'] for u in battle['defenders']) else 'attackers'
    row['works']=dict(grade=grade,moat=moat,capacity=capacity,gate=capacity,fort=fort,
                      engine='stone' if moat else 'ram',defence='hold',opened=False)


def validate(game,state,battle,row):
    sample=dict(fort=row['fort'])
    initialize(game,state,battle,sample)
    default=sample['works']
    w=row.get('works')
    if (not isinstance(w,dict) or set(w)-{'wear'}!=set(default) or
            type(w.get('wear', 0)) is not int or not 0 <= w.get('wear', 0) < 1000 or
            (w.get('wear', 0) and (w['opened'] or w['fort'] != 'defenders')) or
            any(type(w[k]) is not type(v) for k,v in default.items()) or
            any(w[k]!=default[k] for k in ('grade','moat','capacity','fort')) or
            not 0<=w['gate']<=w['capacity'] or w['engine'] not in ASSAULTS or
            w['defence'] not in DEFENCES or w['opened']!=(w['gate']==0)):
        raise ValueError('Invalid siege works')


def walls(row,base):
    w=row['works']
    x=6 if w['fort']=='defenders' else 9
    if w['opened']:
        # A ladder opens an additional lane above the gate.
        return base-{(x,3),(x,7)} if w['engine']=='ladder' else base
    return base|{(x,y) for y in (1,4,5,6,9)}


def advance(state,battle,row,stunned=()):
    """Resolve the gate once at round start. Return crews busy for this round."""
    w=row['works']
    if w['opened']:
        return ()
    crews=[]
    side=w['fort']
    enemy='attackers' if side=='defenders' else 'defenders'
    engine=w['engine']
    if engine=='parley':
        from .tactical_ai import _ration_nutrition
        soldiers=lambda s:sum(u['troops'] for u in battle[s])
        if (side=='defenders' and soldiers(enemy)>=2*soldiers(side) and
                _ration_nutrition(state,battle,side)<=battle_supply.daily_units(battle,side)):
            w['gate']=0
            for piece in row['units']:
                if piece['side']==side:
                    row['piece_orders'][side][piece['id']]='retreat'
            battle['log'].append('守軍糧盡，接受勸降，開門退離本次交鋒。')
        else:
            battle['log'].append('守軍拒降，改用衝車。')
            w['engine']='ram'
    else:
        power={'ram':4-2*int(w['moat']), 'stone':3, 'ladder':2}[engine]
        if w['defence']=='sally':
            power+=1
        boost={side:0,enemy:0}
        for p in row['units']:
            team=p['side']
            if row.get('piece_orders',{}).get(team,{}).get(p['id'])!='engineer':continue
            crews.append(p['id'])
            if team not in stunned and p['troops'] and not p['withdrawn']:
                boost[team]+=1
        if crews:
            power=max(1,power+boost[enemy]-boost[side])
        if side == 'defenders':
            # Accumulate sub-point wear. Even a one-point engineer attack
            # eventually opens a reinforced gate. Siege-engine force is unchanged.
            resist = battle_command.resistance(state, battle['target'])
            wear = w.get('wear', 0) + (power * 1000000 + resist // 2) // resist
            power, w['wear'] = divmod(wear, 1000)
        if crews:
            battle['log'].append(f"助攻 {boost[enemy]} 隊 · 加固 {boost[side]} 隊 · 城門損失 {min(power,w['gate'])}。")
        w['gate']=max(0,w['gate']-power)
    if not w['gate']:
        w.pop('wear', None)
        w['opened']=True
        # Crews spend this round on the gate, then rejoin the line.
        if crews:
            for orders in row['piece_orders'].values():
                for ident,value in orders.items():
                    if value=='engineer':orders[ident]='advance'
        battle['log'].append('雲梯登城，側翼已通。' if engine=='ladder' else '城門已開，部隊可進城交鋒。')
    battle['log'][:]=battle['log'][-80:]
    return crews

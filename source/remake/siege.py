"""Persistent castle soldier encounters with recovered native deployment data.

Original tables and soldier arithmetic are bounded declarative Python; this
module neither loads a ROM nor runs recovered machine code. Training, leadership and guard
remain documented remake adjustments after the original contact calculation.
Formation/order edits and movement previews consume no RNG.
"""
from functools import lru_cache
from copy import deepcopy
from .errors import GameError
from . import battle_command, battle_experience, battle_grid, presentation, equipment
from .officers import OFFICER_TROOP_CAP

SCHEMA = 'tk2-siege-v1'
from contextvars import ContextVar

delegated = ContextVar('delegated_battle',default=None)
SIDES = ('attackers', 'defenders')
KINDS = ('infantry', 'archer', 'cavalry', 'general')
ORDERS = ('advance', 'retreat', 'wait', 'surround')
SPECIAL = {'infantry':'brace', 'archer':'volley', 'cavalry':'pursue'}
MAX_ROUNDS = 200
SQUAD_SLOTS = 10
NATIVE_SQUAD_SIZE = 100
MAX_SQUAD_SIZE = OFFICER_TROOP_CAP // SQUAD_SLOTS
# physical14, X pointers B794 / Y pointers B7A0; slot0 is the commander.
FORMATIONS = (
 ((1,2,2,2,3,3,3,4,4,5,3),(5,1,2,3,4,5,6,7,8,9,9)),
 ((1,4,4,2,2,3,3,4,4,5,5),(5,4,6,4,6,3,7,2,8,1,9)),
 ((1,3,2,2,2,2,3,3,4,4,5),(5,5,4,6,2,8,3,7,4,6,5)),
 ((1,2,2,3,3,3,4,4,5,5,5),(5,4,6,3,5,7,4,6,3,5,7)),
 ((1,3,3,8,8,6,6,7,7,7,7),(5,4,6,2,8,2,8,1,9,2,8)),
 ((1,3,3,8,8,1,1,3,3,2,2),(5,4,6,2,8,3,7,2,8,1,9)),
)
# Each level has the >=80, >=50 and <50 martial threshold pairs.
THRESHOLDS = (
 ((6,9),(8,10),(8,11)),((5,9),(7,10),(7,11)),
 ((5,8),(6,9),(6,10)),((4,7),(5,8),(6,9)),
 ((3,6),(4,8),(5,9)),((2,6),(4,7),(4,8)),
 ((2,5),(3,6),(4,7)),((1,5),(2,6),(3,7)),
)
# Original16x10 castle collision classes, physical1:8A30 / bank15:CB59.
WALLS = frozenset(((6,0),(11,0),(11,1),(6,2),(11,2),(6,3),(7,3),
 (8,3),(9,3),(11,3),(6,7),(7,7),(8,7),(9,7),(11,7),(6,8),(11,8),(11,9)))
MIRRORED_WALLS = frozenset((15-x, y) for x, y in WALLS)
FIELDS = {'schema','actor','target','fort','map_id','cell','stage','round',
          'formations','orders','units'}
OPTIONAL_FIELDS = {'works','ground','mode','piece_orders','events','attack_bases','squad_sizes'}
PIECE_FIELDS = {'id','side','kind','x','y','troops','health','withdrawn'}
EVENT_FIELDS = {'kind','actor','target','from','to','loss'}
EVENT_KINDS = ('move','melee','arrow','retreat','surround')
MAX_EVENTS = 44


def attack_base(martial, roll):
    """Original physical15 C991; RNG source is the campaign's shared stream."""
    if type(martial)is not int or not 1<=martial<=100 or type(roll)is not int or not 0<=roll<9:
        raise ValueError('Invalid soldier attack seed')
    coefficient=45 if martial<65 else 50 if martial<80 else 55 if martial<87 else 60 if martial<92 else 65 if martial<97 else 70
    return max(1,martial*coefficient//100+9-roll)


def soldier_damage(base, troops, kind, target_kind, weapon=0, armor=0, ranged=False):
    """Original physical14 A84D/A871/A8F2, before remake training/guard.

    C991 provides a once-per-encounter martial base. A84D scales the archer's
    base to60% in contact, A871 to70% on a ray. A8F2 applies the attacking
    slot's count band, then cavalry or general defence. Equipment affects the
    general slot only; it does not increase every soldier's damage.
    """
    if (type(base)is not int or not 1<=base<=79 or type(troops)is not int or not 0<=troops<=100
            or kind not in KINDS or target_kind not in KINDS
            or type(weapon)is not int or not 0<=weapon<=255 or type(armor)is not int or not 0<=armor<=255
            or type(ranged)is not bool):raise ValueError('Invalid soldier damage inputs')
    if troops==0:return 0
    if kind=='archer':base=base*(70 if ranged else 60)//100
    if kind=='general':base=(base+weapon)&255
    rate=20 if troops<15 else 40 if troops<35 else 50 if troops<60 else 70 if troops<80 else 85 if troops<90 else 95 if troops<100 else 100
    loss=base*rate//100
    if target_kind=='general':loss=max(0,loss//2-armor)
    elif target_kind=='cavalry':loss=loss//2+loss//4
    return loss


def _mode(row):
    return row.get('mode','siege')


def _squad_size(row, side):
    return row.get('squad_sizes', {}).get(side, NATIVE_SQUAD_SIZE)


def _order(row,piece):
    return row.get('piece_orders',{}).get(piece['side'],{}).get(piece['id'],row['orders'][piece['side']][piece['kind']])


def _legal_order(row,kind,value,*,individual=False):
    if type(value)is not str:return False
    if value in ORDERS:return True
    if 'ground' not in row or row['stage']=='formation':return False
    if value=='engineer':
        return (individual and kind!='general' and 'works' in row
                and not row['works']['opened'] and row['works']['engine']!='parley')
    return value==SPECIAL.get(kind)


def _valid_pieces(row,side,orders):
    own=[p for p in row['units'] if p['side']==side]
    return (isinstance(orders,dict) and len(orders)==len(own)
            and sum(v=='engineer' for v in orders.values())<=2
            and all(_legal_order(row,p['kind'],orders.get(p['id']),individual=True) for p in own))


def _event(row,kind,piece,target=None,*,start=None,loss=0):
    events=row.setdefault('events',[])
    if len(events)>=MAX_EVENTS:return
    point=lambda p:dict(x=p['x'],y=p['y'])
    events.append(dict(kind=kind,actor=piece['id'],target=target['id']if target else None,
        **{'from':start or point(piece),'to':point(target or piece)},loss=loss))


def _side(battle, ident):
    return next((side for side in SIDES if any(u['id']==ident for u in battle[side])), None)


def _main(battle, row, side):
    return next(u for u in battle[side] if u['id'] in (row['actor'],row['target']))


def _live(piece):
    return not piece['withdrawn'] and (piece['health']>1 if piece['kind']=='general' else piece['troops']>0)


def _opposite(side):
    return SIDES[1] if side==SIDES[0] else SIDES[0]


def _player_side(state):
    return battle_grid.player_side(state,state.battle) or 'defenders'


def player_engaged(state,row=None):
    if delegated.get() is state:return False
    battle=state.battle
    if battle_grid.player_side(state,battle) is None:
        return False
    if not {'coalition', 'reinforcements'} & battle['extended'].keys():
        return True
    row=row if row is not None else battle['extended']['siege']
    return any(state.officers[row[key]].faction_id==state.player for key in ('actor','target'))


def _walls(battle, row):
    if _mode(row)=='field':return frozenset()
    base=WALLS if _side(battle,row['fort'])=='defenders' else MIRRORED_WALLS
    if 'works' in row:
        from . import battle_works
        return battle_works.walls(row,base)
    return base


def _position(side, kind, slot, formation, fortified):
    selected = (4 if kind=='archer' else 5) if fortified else formation
    xs,ys=FORMATIONS[selected]
    return (xs[slot] if side=='attackers' else 15-xs[slot]),ys[slot]


def _deploy(game,state,row):
    battle=state.battle;pieces=[];squad_sizes={}
    for side in SIDES:
        unit=_main(battle,row,side);officer=state.officers[unit['id']]
        total=unit['troops']
        if type(total)is not int or not 1<=total<=OFFICER_TROOP_CAP:
            raise GameError('每名武將須帶兵1至10000人，最多十隊。')
        count=min(SQUAD_SLOTS,(total+NATIVE_SQUAD_SIZE-1)//NATIVE_SQUAD_SIZE)
        size=max(NATIVE_SQUAD_SIZE,(total+count-1)//count)
        squad_sizes[side]=size
        group=0 if unit['martial']>=80 else 1 if unit['martial']>=50 else 2
        a,b=THRESHOLDS[min(7,officer.tier)][group]
        fortified=unit['id']==row['fort']
        if fortified:a=0
        for slot in range(count+1):
            kind='general' if slot==0 else 'infantry' if slot<a else 'archer' if slot<b else 'cavalry'
            troops=0 if slot==0 else min(size,total-(slot-1)*size)
            health=battle['extended']['support'][str(unit['id'])]['health'] if slot==0 else troops
            x,y=_position(side,kind,slot,row['formations'][side] or 0,fortified)
            pieces.append(dict(id=('a'if side=='attackers'else'd')+str(slot),side=side,
                               kind=kind,x=x,y=y,troops=troops,health=health,withdrawn=False))
    row['units']=pieces
    if any(size>NATIVE_SQUAD_SIZE for size in squad_sizes.values()):
        row['squad_sizes']=squad_sizes


def _ground(state,battle,row):
    from . import battle_grid, troop_types
    values={}
    for side in SIDES:
        unit=_main(battle,row,side)
        officer=state.officers[unit['id']]
        affinity=troop_types.effective_affinity(officer.person_id,officer.profile.terrain_affinity)
        values[side]=[battle_grid.tile_class(battle,unit),affinity==2]
    return values


def begin(game,state,actor,target,context):
    battle=state.battle
    row=dict(schema=SCHEMA,actor=actor['id'],target=target['id'],**deepcopy(context),
             stage='formation',round=1,formations={side:3 for side in SIDES},
             orders={side:{kind:('wait' if _main_id==context['fort'] and kind=='general' else 'advance')for kind in KINDS}
                     for side,_main_id in ((_side(battle,actor['id']),actor['id']),(_side(battle,target['id']),target['id']))},units=[])
    if player_engaged(state,row):
        row['formations'][_player_side(state)]=None
    _deploy(game,state,row)
    row.update(mode=context.get('mode','siege'),piece_orders={side:{p['id']:row['orders'][side][p['kind']]for p in row['units']if p['side']==side}for side in SIDES},events=[],attack_bases=None)
    if context['map_id'].startswith('gis-'):
        row['ground']=_ground(state,battle,row)
        if _mode(row)=='siege':
            from . import battle_works
            battle_works.initialize(game,state,battle,row)
    if 'industry' in state.extension.get('strategy_council',{}):
        from . import industry
        industry.arm_battle(state,battle,row)
    battle['extended']['siege']=row
    battle['log'].append('接觸城砦守軍，進入攻城戰；請先選擇陣形。'if _mode(row)=='siege'else'雙方部隊接觸，進入兵士戰；請先選擇陣形。')
    battle['log'][:]=battle['log'][-80:]
    return row


def _require(game,state,payload,stages):
    battle=state.battle
    row=(battle or {}).get('extended',{}).get('siege')
    if (state.phase!='battle' or not row or payload.get('battle_id')!=battle['id']
            or row['stage'] not in stages or battle['extended']['duel'] or not player_engaged(state,row)):
        raise GameError('目前不能執行這項攻城操作。')
    return battle,row


def form(game,state,payload):
    battle,row=_require(game,state,payload,('formation',))
    value=payload.get('formation')
    if type(value)is not int or not 0<=value<=3:raise GameError('請選擇四種陣形之一。')
    if 'assault' in payload:
        from . import battle_works
        w=row.get('works')
        if not w:raise GameError('操作参数无效。')
        defending=w['fort']==_player_side(state)
        if payload['assault'] not in (battle_works.DEFENCES if defending else battle_works.ASSAULTS):
            raise GameError('操作参数无效。')
        w['defence' if defending else 'engine']=payload['assault']
    row['formations'][_player_side(state)]=value
    _deploy(game,state,row);row['stage']='orders'
    battle['log'].append('陣形已確定，請分別下達步、弓、騎、將的命令。')
    battle['log'][:]=battle['log'][-80:]


def orders(game,state,payload):
    _,row=_require(game,state,payload,('orders','combat'))
    side=_player_side(state)
    value=payload.get('piece_orders')
    if value is not None:
        if not _valid_pieces(row,side,value):
            raise GameError('請為本方每隊士兵與主將各選擇一項有效命令。')
        selected=dict(value)
    else:
        value=payload.get('orders')
        if (not isinstance(value,dict) or set(value)!=set(KINDS)
                or any(not _legal_order(row,k,v) for k,v in value.items())):
            raise GameError('請為步、弓、騎、將各選擇一項有效命令。')
        row['orders'][side]=dict(value)
        selected={p['id']:value[p['kind']] for p in row['units'] if p['side']==side}
    # Only old engagements lack per-piece orders. Leave the opponent's
    # existing overrides intact and avoid rebuilding both sides on each edit.
    if 'piece_orders' not in row:
        other=_opposite(side)
        row['piece_orders']={other:{p['id']:row['orders'][other][p['kind']]
                                    for p in row['units'] if p['side']==other}}
    row['piece_orders'][side]=selected
    row['stage']='combat'


def _sync(state,row):
    battle=state.battle
    for side in SIDES:
        unit=_main(battle,row,side)
        troops=sum(p['troops'] for p in row['units'] if p['side']==side and p['kind']!='general')
        general=next(p for p in row['units']if p['side']==side and p['kind']=='general')
        unit['troops']=troops
        battle['extended']['support'][str(unit['id'])]['health']=max(1,general['health'])


def _finish(game,state,row,reason):
    _sync(state,row)
    battle=state.battle
    battle['extended'].pop('siege',None)
    battle['log'].append(reason.replace('攻城','兵士') if _mode(row)=='field' else reason)
    battle['log'][:]=battle['log'][-80:]
    own=_side(battle,row['actor']);foe=_opposite(own)
    actor=next(u for u in battle[own]if u['id']==row['actor'])
    claimant=_main(battle,row,'attackers')['id']
    if player_engaged(state,row):
        game._finish_action(state,actor,own,foe,claimant=claimant)
    else:game._battle_result(state,claimant=claimant)


def withdraw(game,state,payload):
    _,row=_require(game,state,payload,('formation','orders','combat'))
    _finish(game,state,row,'部隊退出本次攻城交鋒，返回戰術地圖。')


def _distance(first,second):
    return abs(first['x']-second['x'])+abs(first['y']-second['y'])


def _ray_target(row,piece,enemies,reach=4):
    # Original baseline ray probes accept distances2..4. Castle class4/5
    # does not block these arrows; a nearer occupied cell does.
    # Valid only for this shot. The next squad may move or kill a blocker.
    occupied={(p['x'],p['y']):p for p in row['units'] if _live(p)}
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        for distance in range(1,reach+1):
            x,y=piece['x']+dx*distance,piece['y']+dy*distance
            found=occupied.get((x,y))
            if found:
                if found in enemies and distance>=2:return found
                break
    return None


def _pursuit(piece,enemies):
    # Re-evaluate after each of the horse's two actions, including a kill.
    return min(enemies,key=lambda p:(p['kind']!='archer',_distance(piece,p),p['health'],p['id']))


def _stance_damage(row,piece,target,loss,ranged):
    if _order(row,piece)=='volley' and ranged:
        loss=loss*85//100
    if _order(row,target)=='brace':
        if ranged:return loss*120//100
        if piece['kind']=='cavalry':return loss*60//100
    return loss


# Each 16-bit row occupies one contiguous lane of a 160-bit board.
_BOARD = (1 << 160) - 1
_WEST = _BOARD // 65535
_EAST = _WEST << 15


def _neighbors(cells):
    return (((cells & ~_EAST) << 1 | (cells & ~_WEST) >> 1 |
             cells << 16 | cells >> 16) & _BOARD)


@lru_cache(maxsize=3)
def _open_cells(walls):
    return _BOARD ^ sum(1 << (y * 16 + x) for x, y in walls)


def _move_toward(battle, row, piece, goal, *, retreat=False):
    """Reverse distance layers find all shortest first steps; break ties at the source."""
    x, y = piece['x'], piece['y']
    gx, gy = goal
    if not 0 <= gx < 16 or (not retreat and not 0 <= gy < 10):
        return False
    origin = 1 << (y * 16 + x)
    target = (1 << (gy * 16 + gx)) if 0 <= gy < 10 else 0
    free = _open_cells(_walls(battle, row))
    if target and not free & target:
        return False
    for unit in row['units']:
        if unit is not piece and _live(unit):
            free &= ~(1 << (unit['y'] * 16 + unit['x']))
    if retreat:
        goals = (_WEST << gx) & free
    else:
        goals = target if target & free else _neighbors(target) & free
    if goals & origin:
        return False
    first_steps = _neighbors(origin) & free
    if not first_steps:
        return False
    layer = goals
    while layer and not layer & first_steps:
        free &= ~layer
        layer = _neighbors(layer) & free
    if not layer:
        return False

    # Forward BFS preferred the closer axis (horizontal first on equal gaps),
    # then up, left, right, down. Only its first step is ever committed.
    horizontal = (1 if gx > x else -1, 0)
    vertical = (0, 1 if gy > y else -1)
    preferred = [horizontal] if gx != x else []
    if gy != y:
        preferred.insert(0 if abs(gy-y) > abs(gx-x) else len(preferred), vertical)
    for dx, dy in (*preferred, (0,-1), (-1,0), (1,0), (0,1)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < 16 and 0 <= ny < 10 and layer & (1 << (ny*16 + nx)):
            piece['x'], piece['y'] = nx, ny
            return True
    raise AssertionError('Reachable layer has no adjacent first step')


def contact_panels(state, battle, row):
    return battle_command.panels(state, battle, [_main(battle, row, s) for s in SIDES],
                                 fort=row.get('fort'))


def _hit(game,state,row,piece,target,*,ranged=False,panels=None):
    battle=state.battle;actor=_main(battle,row,piece['side']);victim=_main(battle,row,target['side'])
    previous_troops = victim['troops']
    if row.get('attack_bases')is None:
        row['attack_bases']={side:attack_base(_main(battle,row,side)['martial'],state.rng.next()%9)for side in SIDES}
    acting_officer=state.officers[actor['id']];defending_officer=state.officers[victim['id']]
    weapon=equipment.item('weapon',acting_officer.weapon_id)['power']
    armor=equipment.item('armor',defending_officer.armor_id)['power']
    size=_squad_size(row,piece['side'])
    count=(piece['health'] if piece['kind']=='general'
           else (piece['troops']*NATIVE_SQUAD_SIZE+size-1)//size)
    base = row['attack_bases'][piece['side']]
    if piece['kind'] != 'general' and target['kind'] != 'general':
        # Keep the two original shared rolls, including mid-contact saves.
        # The general still fights personally with the original martial base.
        roll = max(0, min(8, attack_base(actor['martial'], 0) - base))
        base = attack_base(battle_command.REGULAR, roll)
    loss=soldier_damage(base,count,piece['kind'],target['kind'],weapon,armor,ranged)
    if piece['kind']!='general' and target['kind']!='general':
        loss=loss*size//NATIVE_SQUAD_SIZE
    # The city training rule predates this soldier reconstruction. Preserve it
    # explicitly after original arithmetic; it is not a native coefficient.
    support=battle['extended']['support'][str(victim['id'])]
    training=battle['extended']['support'][str(actor['id'])].get('morale',70)
    spirit = battle['extended']['support'][str(actor['id'])].get('garrison_spirit', 100)
    loss = loss * max(80, min(110, 100 + (training-70)//3)) * spirit // 10000
    if 'ground' in row:
        from . import battle_survey
        ground,naval=row['ground'][piece['side']]
        pressure=0 if ranged else battle_survey.pressure(piece,target,row['units'])
        rate=battle_survey.attack_percent(piece['kind'],ground,row['formations'][piece['side']],
                                         naval,ranged,row['round']<=3,pressure)
        w=row.get('works')
        if w and piece['side']==w['fort']:
            if not w['opened'] and ranged:rate+=w['grade']*5
            if w['defence']=='sally' and not ranged:rate+=15
        loss=loss*rate//100
        loss=_stance_damage(row,piece,target,loss,ranged)
    if target['kind'] != 'general':
        if panels is None:
            panels = contact_panels(state, battle, row)
        loss = battle_command.losses(loss, (panels[actor['id']], panels[victim['id']]))
    if 'industry' in state.extension.get('strategy_council',{}):
        from .industry import equipped_damage
        loss=equipped_damage(state,actor['id'],victim['id'],piece['kind'],target['kind'],loss)
    if support['guard']:loss//=2;support['guard']-=1
    before=target['health']if target['kind']=='general'else target['troops']
    loss=min(before,loss)
    if target['kind']=='general':
        target['health']=max(1,target['health']-loss)
        if target['health']==1:
            for p in row['units']:
                if p['side']==target['side']and p['kind']!='general':p['troops']=p['health']=0
    else:
        target['troops']-=loss;target['health']=target['troops']
    _event(row,'arrow'if ranged else'melee',piece,target,loss=before-(target['health']if target['kind']=='general'else target['troops']))
    _sync(state,row)
    battle_experience.attack(battle,actor['id'],victim['id'],previous_troops-victim['troops'],
                             injured=target['kind']=='general' and target['health']<before,
                             ordinary=target['kind']!='general',cause='siege_shot' if ranged else 'siege_melee')


def _duel(game,state,row):
    """Original general contact enters the existing duel, without another AP."""
    battle=state.battle
    own=_player_side(state);actor=_main(battle,row,own);target=_main(battle,row,_opposite(own))
    before=presentation.snapshot(game,state)
    battle['extended']['duel']=dict(actor=actor['id'],target=target['id'],round=1,log=[])
    battle_experience.attack(battle,actor['id'],target['id'])
    battle['log'].append('雙方主將接觸，進入單挑。')
    battle['log'][:]=battle['log'][-80:]
    presentation.record(game,state,before,kind='duel_start',actor=actor['id'],target=target['id'],own=own)
    return True


def synchronize_duel(state):
    battle=state.battle
    if not battle or not battle['extended'].get('siege'):return
    row=battle['extended']['siege']
    for side in SIDES:
        unit=_main(battle,row,side)
        general=next(p for p in row['units']if p['side']==side and p['kind']=='general')
        general['health']=battle['extended']['support'][str(unit['id'])]['health']
        if unit['troops']==0:
            for p in row['units']:
                if p['side']==side and p['kind']!='general':p['troops']=p['health']=0


def finish_duel(game,state):
    battle=state.battle;row=battle['extended']['siege']
    battle['log'][:]=battle['log'][-80:]
    synchronize_duel(state)
    if any(_main(battle,row,side)['troops']==0 for side in SIDES):
        _finish(game,state,row,'主將已敗，攻城交鋒結束。')
    else:
        row['round']+=1
        if row['round']>MAX_ROUNDS:_finish(game,state,row,'攻城交鋒已達二百巡，雙方停止本次接戰。')
        else:row['stage']='orders'


def _surround(state,row):
    # Manual requires a weakened commander and surrounding without attacks;
    # the remake threshold is explicit and deterministic rather than guessing
    # an unverified native surrender probability.
    battle=state.battle
    for general in (p for p in row['units']if p['kind']=='general'and _live(p)and p['health']<=30):
        neighbors=[p for p in row['units']if p['side']!=general['side']and _live(p)
                   and _order(row,p)=='surround'and _distance(p,general)==1]
        if len(neighbors)<3:continue
        side=general['side'];unit=_main(battle,row,side)
        battle['extended']['surrenders'][str(unit['id'])]=unit['troops']
        battle_experience.depart(battle, unit['id'])
        for p in row['units']:
            if p['side']==side and p['kind']!='general':p['troops']=p['health']=0
        _sync(state,row)
        return True
    return False


def _step_turn(game,state,row):
    battle=state.battle
    row['events']=[]
    initiating=_side(battle,row['actor']);side_order=(initiating,_opposite(initiating))
    stunned=set()
    for side in SIDES:
        unit=_main(battle,row,side);support=battle['extended']['support'][str(unit['id'])]
        if support['stunned']:support['stunned']-=1;stunned.add(side)
    crews=()
    if 'works' in row:
        from . import battle_works
        crews=battle_works.advance(state,battle,row,stunned)
    panels = contact_panels(state, battle, row)
    for kind in KINDS:
        by_side={side:[p for p in row['units']if p['side']==side and p['kind']==kind]for side in SIDES}
        for index in range(max(len(p)for p in by_side.values())):
            for side in side_order:
                if side in stunned or index>=len(by_side[side]):continue
                piece=by_side[side][index]
                if piece['id'] in crews:continue
                for _ in range(2 if kind in ('cavalry','general')else 1):
                    if not _live(piece):break
                    enemies=[p for p in row['units']if p['side']!=side and _live(p)]
                    if not enemies:break
                    order=_order(row,piece)
                    if order=='retreat':
                        edge=0 if side=='attackers'else 15
                        start=dict(x=piece['x'],y=piece['y'])
                        if piece['x']==edge:piece['withdrawn']=True
                        else:_move_toward(battle,row,piece,(edge,piece['y']),retreat=True)
                        _event(row,'retreat',piece,start=start)
                        if piece['kind']=='general'and piece['withdrawn']:
                            _finish(game,state,row,'主將退出攻城戰，部隊返回戰術地圖。');return
                        continue
                    adjacent=[p for p in enemies if _distance(piece,p)==1]
                    target=_pursuit(piece,adjacent) if adjacent and order=='pursue' else next(iter(adjacent),None)
                    if target is None and kind=='archer'and order in ('advance','volley'):
                        reach=5 if 'ground' in row and row['ground'][side][0]==4 else 4
                        if order=='volley':reach+=1
                        if 'works' in row and row['works']['fort']==side and not row['works']['opened']:
                            reach+=1
                        target=_ray_target(row,piece,enemies,reach)
                    if target is not None and order!='surround':
                        if kind=='general'and target['kind']=='general'and _duel(game,state,row):return
                        _hit(game,state,row,piece,target,panels=panels,ranged=kind=='archer'and _distance(piece,target)>1)
                    elif order not in ('wait','brace','volley'):
                        # Manual42: advance toward the enemy commander and
                        # attack troops met along the way. Chasing a closer
                        # wall archer can otherwise pin infantry on the wall.
                        enemy=_pursuit(piece,enemies) if order=='pursue' else next((p for p in enemies if p['kind']=='general'),None)
                        if enemy is None:enemy=min(enemies,key=lambda p:(_distance(piece,p),p['id']))
                        start=dict(x=piece['x'],y=piece['y'])
                        if _move_toward(battle,row,piece,(enemy['x'],enemy['y'])):
                            _event(row,'surround'if order=='surround'else'move',piece,start=start)
                    if any(_main(battle,row,s)['troops']==0 for s in SIDES):
                        _finish(game,state,row,'攻城交鋒已分勝負，返回戰術地圖。');return
    if _surround(state,row):
        _finish(game,state,row,'敵將被包圍而降伏，攻城交鋒結束。');return
    row['round']+=1
    if row['round']>MAX_ROUNDS:
        _finish(game,state,row,'攻城交鋒已達二百巡，雙方停止本次接戰。');return
    row['stage']='orders'
    title='兵士戰'if _mode(row)=='field'else'攻城戰'
    battle['log'].append(f'{title}第{row["round"]-1}巡結束。')
    battle['log'][:]=battle['log'][-80:]


def _step(game,state,row):
    before=presentation.snapshot(game,state)
    if before is None:
        # No playback receipt for this step. Resolve exactly once without copying the board.
        _step_turn(game,state,row)
        return
    old=deepcopy(row)
    captures=getattr(game,'_presentation_capture',None)
    cursor=len(captures)if captures is not None else None
    _step_turn(game,state,row)
    # Keep the final piece state in the transient command receipt, including
    # a decisive hit whose persistent encounter was removed by _finish.
    presentation.record(game,state,before,kind='soldier_step',actor=row['actor'],target=row['target'],
        own=_side(state.battle,row['actor'])if state.battle else None,
        soldiers=dict(before=old,after=deepcopy(row)))
    if captures is not None and cursor is not None and len(captures)>cursor and captures[-1].get('kind')=='soldier_step':
        # A commander contact can append duel_start inside the turn. The real
        # soldier movement must be shown before that newly opened duel.
        captures.insert(cursor,captures.pop())


def step(game,state,payload):
    _,row=_require(game,state,payload,('combat',))
    _step(game,state,row)


def auto(game,state):
    """AI-only encounters execute exactly the same formations/orders/steps."""
    row=state.battle['extended']['siege'];row['stage']='combat'
    for _ in range(MAX_ROUNDS):
        if state.battle is None or not state.battle['extended'].get('siege'):return
        row=state.battle['extended']['siege'];row['stage']='combat';_step(game,state,row)
        # AI-only general contacts run the same duel actions and equipment
        # service as the player. Policy chooses a legal move, never damage.
        for _ in range(20):
            battle=state.battle
            if not battle or not battle['extended']['duel']:break
            actor=battle['extended']['duel']['actor']
            hp=battle['extended']['support'][str(actor)]['health']
            game._duel_action(state,dict(battle_id=battle['id'],move='desperate'if hp<=30 else 'strike'))
            synchronize_duel(state)
        if state.battle and state.battle['extended']['duel']:
            raise GameError('攻城單挑未能在二十合內結束。')
    if state.battle and state.battle['extended'].get('siege'):
        raise GameError('攻城戰未能在限定巡數內結束。')


def validate(game,state,battle):
    row=battle['extended'].get('siege')
    if 'siege' not in battle['extended']:return
    if (not isinstance(row,dict)or not FIELDS<=set(row)or set(row)-FIELDS-OPTIONAL_FIELDS or row['schema']!=SCHEMA
            or state.phase!='battle'or battle['outcome']
            or row['stage']not in ('formation','orders','combat')
            or type(row['round'])is not int or not 1<=row['round']<=MAX_ROUNDS):
        raise ValueError('Invalid siege stage')
    if (not all(any(type(row[k])is type(u['id'])and row[k]==u['id']for side in SIDES for u in battle[side])for k in ('actor','target'))
            or (row['fort']is not None and not any(type(row['fort'])is type(u['id'])and row['fort']==u['id']for side in SIDES for u in battle[side]))
            or _side(battle,row['actor'])==_side(battle,row['target'])
            or not isinstance(row['cell'],dict)or set(row['cell'])!={'x','y'}
            or any(type(row['cell'][axis])is not int for axis in ('x','y'))):
        raise ValueError('Invalid siege participants')
    context=(battle_grid.encounter_context if hasattr(battle_grid,'encounter_context')else battle_grid.siege_context)(battle,row['actor'],row['target'])
    if not context or any(context.get(k)!=row[k]for k in ('fort','map_id','cell'))or _mode(row)!=context.get('mode','siege'):
        raise ValueError('Invalid soldier encounter terrain')
    if row['map_id'].startswith('gis-') and _mode(row)=='siege':
        from . import battle_works
        battle_works.validate(game,state,battle,row)
    elif 'works' in row:
        raise ValueError('Unexpected siege works')
    if row['map_id'].startswith('gis-'):
        if row.get('ground')!=_ground(state,battle,row):
            raise ValueError('Invalid encounter terrain')
    elif 'ground' in row:
        raise ValueError('Unexpected encounter terrain')
    if _mode(row)not in ('field','siege'):raise ValueError('Invalid soldier encounter mode')
    duel=battle['extended']['duel']
    if duel is not None and(row['stage']!='combat'or {duel['actor'],duel['target']}!={row['actor'],row['target']}):raise ValueError('Invalid siege duel')
    if set(row['formations'])!=set(SIDES)or any(v is not None and(type(v)is not int or not 0<=v<=3)for v in row['formations'].values()):raise ValueError('Invalid siege formation')
    player=_player_side(state)
    if (row['stage']=='formation')!=(row['formations'][player]is None)and player_engaged(state,row):raise ValueError('Invalid siege formation stage')
    if any(value is None and(side!=player or row['stage']!='formation')for side,value in row['formations'].items()):raise ValueError('Invalid siege waiting formation')
    if set(row['orders'])!=set(SIDES)or any(not isinstance(o,dict)or set(o)!=set(KINDS)or any(not _legal_order(row,k,v) for k,v in o.items()) for o in row['orders'].values()):raise ValueError('Invalid siege orders')
    if not isinstance(row['units'],list)or not 4<=len(row['units'])<=22:raise ValueError('Invalid siege pieces')
    if 'squad_sizes' in row:
        sizes=row['squad_sizes']
        if (not isinstance(sizes,dict) or set(sizes)!=set(SIDES)
                or any(type(size)is not int or not NATIVE_SQUAD_SIZE<=size<=MAX_SQUAD_SIZE for size in sizes.values())
                or max(sizes.values())==NATIVE_SQUAD_SIZE):
            raise ValueError('Invalid siege squad sizes')
    seen=set();occupied=set();walls=_walls(battle,row)
    for p in row['units']:
        if (not isinstance(p,dict)or set(p)!=PIECE_FIELDS or p['side']not in SIDES or p['kind']not in KINDS
                or not isinstance(p['id'],str)or p['id']in seen
                or type(p['x'])is not int or not 0<=p['x']<16 or type(p['y'])is not int or not 0<=p['y']<10
                or type(p['troops'])is not int or not 0<=p['troops']<=_squad_size(row,p['side'])
                or type(p['health'])is not int or not 0<=p['health']<=(100 if p['kind']=='general' else _squad_size(row,p['side'])) or type(p['withdrawn'])is not bool
                or p['kind']=='general'and p['troops']!=0 or p['kind']!='general'and p['troops']!=p['health']):raise ValueError('Invalid siege piece')
        seen.add(p['id'])
        if _live(p):
            point=p['x'],p['y']
            if point in occupied or point in walls:raise ValueError('Overlapping siege pieces')
            occupied.add(point)
    for side in SIDES:
        pieces=[p for p in row['units']if p['side']==side];unit=_main(battle,row,side)
        if (sum(p['kind']=='general'for p in pieces)!=1
                or not 2<=len(pieces)<=11
                or (_squad_size(row,side)>NATIVE_SQUAD_SIZE
                    and (len(pieces)!=SQUAD_SLOTS+1 or _squad_size(row,side)>(unit['start']+SQUAD_SLOTS-1)//SQUAD_SLOTS))
                or {p['id']for p in pieces}!={(('a'if side=='attackers'else'd')+str(i))for i in range(len(pieces))}
                or unit['troops']<=0
                or any(p['withdrawn']for p in pieces if p['kind']=='general')
                or sum(p['troops']for p in pieces)!=unit['troops']
                or next(p['health']for p in pieces if p['kind']=='general')!=battle['extended']['support'][str(unit['id'])]['health']):raise ValueError('Siege soldier conservation')

    if 'piece_orders'in row:
        value=row['piece_orders']
        if (not isinstance(value,dict)or set(value)!=set(SIDES)
                or any(not _valid_pieces(row,side,value[side]) for side in SIDES)):
            raise ValueError('Invalid individual soldier orders')
    if row.get('attack_bases')is not None:
        value=row['attack_bases']
        if not isinstance(value,dict)or set(value)!=set(SIDES)or any(type(v)is not int or not 1<=v<=79 for v in value.values()):
            raise ValueError('Invalid soldier attack bases')
    events=row.get('events',[])
    if not isinstance(events,list)or len(events)>MAX_EVENTS:raise ValueError('Invalid soldier animation receipt')
    max_loss=max(_squad_size(row,side) for side in SIDES)
    for event in events:
        if (not isinstance(event,dict)or set(event)!=EVENT_FIELDS or event['kind']not in EVENT_KINDS
                or event['actor']not in seen or event['target']is not None and event['target']not in seen
                or type(event['loss'])is not int or not 0<=event['loss']<=max_loss
                or any(not isinstance(event[k],dict)or set(event[k])!={'x','y'}
                       or type(event[k]['x'])is not int or not 0<=event[k]['x']<16
                       or type(event[k]['y'])is not int or not 0<=event[k]['y']<10 for k in ('from','to'))):
            raise ValueError('Invalid soldier animation event')

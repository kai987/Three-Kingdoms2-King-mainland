"""Conditional chapters. The city command and the two end-turn paths share resolve()."""
from dataclasses import replace

from . import dated_events, domestic, officer_relations, youzhou
from .errors import GameError
from .history_stories import STORIES, BY_MONTH
from .officers import transfer_officers

COMMAND = 'history_choice'
RECEIPTS = 'historical_campaigns'
FIELDS = {'branch', 'gold', 'grain', 'morale', 'relation', 'troops'}
# Parent must have taken the historical branch, even after log rotation.
PARENTS = dict(zoujing='zhuo', guangzong='scarves', eunuchs='hejin', capital='eunuchs', changan='lubu',
               sunquan='sunce', wuchao='xuyou', fire='huang', maicheng='white',
               masu='jieting', weiyan='wuzhang', regent='baidi', chengdu='yinping',
               zhonghui='chengdu', seal='himiko', jianye='fleet', jiahq='fleet')
EXISTING = dict(longzhong='historical_three_visits',
                xuyou='historical_guandu', huang='historical_cao_southern_campaign',
                sima='historical_gaopingling', yinping='historical_wei_invades_shu')
# Date, ownership and actual duty outrank the historical script.
DEATH = {'southrevolt':'world-xiongnu-chief', 'zhangjue':607, 'hejin':132, 'lubu':736, 'changan':42, 'sunce':557, 'baidi':952,
         'masu':765, 'wuzhang':440, 'weiyan':189, 'maicheng':147, 'zhonghui':406, 'ganlu':530}
HEIRS = {'southrevolt':81, 'sunce':553, 'baidi':945, 'lubu':42, 'changan':893, 'ganlu':348}
SURRENDER = {'chengdu','jianye','southcourt'}
SOUTH = {'southrevolt','southescort','southcourt'}
RAIDS = dict(guangzong=20, wuchao=40, fire=35, white=20, jieting=25,
             wangling=10, guanqiu=15, dan=25, yinping=20, floodfan=30,
             chencang=15, wuyin=8, qishan=16, jlongxi=6, jtao=8, jescort=7,
             jniutou=12, jxiping=10, jnanan=15, jdidao=8, jtaoxi=10, jduan=16,
             jluo=12, jhouhe=12)
CONFLICTS = set(RAIDS) | (SURRENDER - {'southcourt'}) | {'fleet','jiahq','xuyou','huang','maicheng'}
# Political alternatives still carry a cost but do not remove a person or city.
SPIRIT = dict(zhuo=6, guangyang=-6,
              southescort=8, scarves=10, sunquan=8, wei=10, han=10, wu=10, jin=10, regent=8,
              sima=6, ganlu=-10, khan=10, seal=5, fleet=8, huang=5, himiko=4, steppe=-8,
              capital=-10, eunuchs=-10, kebineng=-10, floodfan=-20, chencang=-4, wuyin=10, qishan=-3,
              jlongxi=-2, jtao=4, jescort=3, jniutou=-8, jxiping=-3, jnanan=-5,
              jdidao=8, jtaoxi=12, jduan=-15, jluo=-3, jhouhe=-10, jiahq=6)
# Target lists are hints for ordinary AI orders, never forced city transfers.
EXPEDITIONS = ('chencang','wuyin','qishan','jlongxi','jtao','jescort','jniutou',
               'jxiping','jnanan','jdidao','jtaoxi','jduan','jluo','jhouhe')
CAMPAIGN_TARGETS = {story.kind: tuple(city for city, _ in story.seats[1:])
                    for story in STORIES.values() if story.key in EXPEDITIONS}
CAMPAIGN_TARGETS['historical_arc_floodfan'] = ('xiangyang',)
CAMPAIGN_TARGETS['historical_arc_fleet'] = ('danyang','lujiang','wuchang','jiangxia',
                                            'nanjun','jianping','yidu')
FRIENDLY = frozenset(('seal','himiko','zoujing'))
COST = 50
REPRIEVES = 'history_reprieves'


def definition(state, person):
    # Save an indexed, validated list. Never mutate the shared scenario template.
    if state and REPRIEVES in state.extension:
        saved = state.extension[REPRIEVES]
        if not isinstance(saved, dict):
            raise ValueError('Invalid historical reprieve collection')
        if person.person_id not in saved or person.death_year is None:
            return person
        return replace(person, death_year=person.death_year + 3)
    return person


def pid(number):
    if isinstance(number,str):
        return number
    return f'san14-candidate-{number:04}'


def kind(key):
    return 'historical_arc_' + key


def decisions(state):
    log = state.extension['events']
    return {r['kind']:r['details'].get('branch') for rows in (log.get('milestones', ()), log['items'])
            for r in rows if r['kind'] in STORIES}


def longzhong_city(state, turn):
    """The audience follows the third visit in its month, at Liu Bei's actual seat."""
    visits = state.extension.get('three_visits')
    if isinstance(visits, list) and len(visits) == 3 and isinstance(visits[2], dict):
        last = visits[2].get('turn')
        if type(last) is int and last <= turn and (last-1)//3 == (turn-1)//3:
            return visits[2].get('city')
    return None


def opening_story(story, catalog):
    # Victory City belongs to the Satavahanas in early starts. The event
    # must not swap its ruler or assume a dynasty that never spawned.
    if story.key in SOUTH and 'south_xiongnu' in catalog.factions:
        seat = catalog.factions['south_xiongnu']['city']
        return story._replace(seats=((seat,'south_xiongnu'), *story.seats[1:]))
    if story.key=='pallava':
        owner = catalog.data['initial_owners'].get('vijayapuri')
        if owner:
            return story._replace(seats=(('vijayapuri',owner),))
    return story


def _due(game, state):
    if (state is None or state.phase != 'city'
            or (game.catalog.data.get('main_scenario') or {}).get('group') == 'if'):
        return ()
    due = BY_MONTH.get(state.year*12 + state.month-1, ())
    if due:
        # These decisions and dynamic diplomacy shipped together. The latter
        # is the persisted opening marker. Never start a new chain in an old
        # save, but honour choices already recorded by a development build.
        from . import diplomacy
        if not diplomacy.modern(state) and STORIES.keys().isdisjoint(state.extension.get(RECEIPTS, {})):
            return ()
        plan = STORIES[kind('longzhong')]
        if plan in due:
            seat = longzhong_city(state, state.turn)
            return tuple(s._replace(seats=((seat, 'shu'),)) if s is plan else s
                         for s in due if s is not plan or seat)
        if any(s.key=='pallava' or s.key in SOUTH for s in due):
            return tuple(opening_story(s,game.catalog) for s in due)
    return due


def _parent_ok(s, receipts, choices, catalog):
    if s.key in youzhou.CHAPTERS and not catalog.data.get('youzhou_opening'):
        return False
    parent = PARENTS.get(s.key)
    if parent and choices.get(kind(parent)) != 'record':
        return False
    if s.key in EXISTING and EXISTING[s.key] not in receipts:
        return False
    if (s.key in ('fleet','jianye') and catalog.data['id'] != 'mainland279-11'
            and choices.get(kind('jin')) != 'record'):
        return False
    if s.key == 'jianye' and choices.get(kind('jiahq')) == 'diverge':
        return False
    if s.key == 'kebineng' and choices.get(kind('khan')) == 'diverge':
        return False
    return True


def _eligible(game, state, s, choices):
    x = state.extension
    receipts = x.get(RECEIPTS, {})
    if state.phase != 'city' or s.kind in receipts or not _parent_ok(s, receipts, choices, game.catalog):
        return False
    if (s.key == 'fleet' and game.catalog.data['id'] == 'mainland279-11'
            and x['leaders'].get('wei') != game.catalog.ids[pid(345)]):
        return False
    if any(city not in state.cities or state.cities[city].owner != side
           or side in x['pending_succession'] or x['leaders'].get(side) is None
           for city, side in s.seats):
        return False
    sides = list(dict.fromkeys(owner for _,owner in s.seats))
    from .historical_campaigns import attack_blocked
    if len(sides) == 2 and s.key in CONFLICTS and attack_blocked(state, *sides):
        return False
    if s.key == 'zoujing':
        from . import diplomacy
        if diplomacy.relation(state, *sides) < 50:
            return False
    if s.key == 'ganlu' and x['leaders']['wei'] not in state.cities['henan'].roster.officer_ids:
        return False
    for person, side, ruler in s.cast:
        ident = game.catalog.ids.get(person)
        officer = state.officers.get(ident)
        if not officer or not officer.alive or officer.faction_id != side:
            return False
        if ruler and x['leaders'][side] != ident:
            # In the revised Han openings He Jin serves the emperor.
            if s.key != 'hejin' or not game.catalog.data.get('han_court'):
                return False
    return True


def _options(game, state, s):
    """Compute only on a candidate month. Never retain a roster across commands."""
    owner = s.seats[0][1]
    city = state.cities[s.seats[0][0]]
    key = s.key
    x = state.extension
    available = True
    if key in DEATH or key == 'xuyou':
        person = DEATH.get(key,217)
        ident = game.catalog.ids[pid(person)]
        away = game._march_ids(state)
        home = next((c for c in state.cities.values() if ident in c.roster.officer_ids),None)
        available = home is not None and ident not in away
        if key == 'ganlu' and game.catalog.ids[pid(130)] in away:
            return None
        if key == 'xuyou':
            target = state.cities['yingchuan']
            available = (available and ident != x['leaders'][owner] and
                         game._city_occupancy(state,target) < game.catalog.rules.city_officer_capacity)
        elif x.get('lifespan') == 'none':
            available = False
        elif x['leaders'][owner] == ident:
            heir = game.catalog.ids.get(pid(HEIRS[key])) if key in HEIRS else None
            if heir is not None:
                candidate = state.officers.get(heir)
                available = (available and candidate is not None and candidate.alive
                             and candidate.faction_id == owner and heir not in away)
            else:
                available = available and any(o.alive and o.faction_id == owner and i!=ident
                                              for i,o in state.officers.items())
        if available:
            return (home,ident)
        return None
    if key=='jin' and game.catalog.ids[pid(345)] in game._march_ids(state):
        return None
    if key in SURRENDER:
        # A busy expedition/convoy cannot be silently discarded on annexation.
        if (any(m['owner']==owner for m in x['travel']['marches'])
                or any(c['owner']==owner for c in x.get('logistics',{}).get('convoys',()))
                or any(state.officers[i].faction_id==owner for i in game._march_ids(state)
                       if i in state.officers)):
            return None
        if key == 'southcourt':
            # A court visit cannot hand the AI's later conquests to Cao Cao.
            if sum(c.owner == owner for c in state.cities.values()) != 1:
                return None
            return (city,None)
        approaches = ('guanghan','jiameng','hanzhong','yinping') if key=='chengdu' else (
            'wujun','lujiang','wuchang','nanjun','chaisang')
        if not any(c in state.cities and state.cities[c].owner=='wei' for c in approaches):
            return None
    return (city,None)


def view(game, state):
    due = _due(game,state)
    if not due or state.player in state.extension['pending_succession']:
        return []
    choices = decisions(state)
    result = []
    for s in due:
        city, owner = s.seats[0]
        if state.player == owner and _eligible(game,state,s,choices):
            result.append(dict(kind=s.kind, city=city, can_record=_options(game,state,s) is not None,
                               cost=min(COST,state.cities[city].gold),
                               reprieve=s.key in DEATH and state.extension.get('lifespan')!='none'))
    return result


def execute(game,state,payload):
    if (set(payload) != {'kind','branch'} or not isinstance(payload['kind'],str)
            or payload['branch'] not in ('record','diverge')):
        raise GameError('歷史抉擇參數無效。')
    s = next((item for item in _due(game,state) if item.kind == payload['kind']), None)
    if (not s or state.player != s.seats[0][1]
            or not _eligible(game,state,s,decisions(state))):
        raise GameError('局勢已變，無法再作此抉擇。')
    options = _options(game,state,s) if payload['branch']=='record' else None
    if not options and payload['branch']=='record':
        raise GameError('人物、戰線或運輸狀態不允許這項處置。')
    _resolve(game,state,s,options)


def finish(game,state):
    due = _due(game,state)
    if not due:
        return
    choices = decisions(state)
    for s in due:
        if not _eligible(game,state,s,choices):
            continue
        owner = s.seats[0][1]
        # The player may still act until the last ten-day period. Never auto-surrender
        # the player's realm or kill their ruler when they skip a prompt.
        if owner == state.player:
            if state.day != 21 or s.key in DEATH or s.key in SURRENDER:
                continue
        options = _options(game,state,s)
        if not options:
            continue
        if s.key in SURRENDER and sum(c.owner==owner for c in state.cities.values()) > 4:
            continue
        _resolve(game,state,s,options)
        choices[s.kind]='record'


def _resolve(game,state,s,options):
    from . import diplomacy
    x, key = state.extension, s.key
    city = state.cities[s.seats[0][0]]
    owner = city.owner
    sides = list(dict.fromkeys(side for _,side in s.seats))
    before = (city.gold, city.grain, domestic.morale(state,city.id))
    actual = dict(branch='record' if options else 'diverge', relation=0, troops=0)
    spirit = SPIRIT.get(key,-6 if key in RAIDS or key in DEATH else 0)
    if not options:
        if key in DEATH and x.get('lifespan')!='none':
            x.setdefault(REPRIEVES,{})[pid(DEATH[key])] = state.turn
        city.gold -= min(COST,city.gold)
        spirit = 4
    elif key == 'longzhong':
        from .historical_campaigns import _has_leaders
        # A diplomatic overture is neither a treaty nor a transfer of territory.
        if diplomacy.KEY in x and 'wu' not in x['pending_succession'] and _has_leaders(state, ('wu',)):
            old = diplomacy.relation(state, owner, 'wu')
            actual['relation'] = diplomacy._change_relation(state, owner, 'wu', 10) - old
    elif key in DEATH:
        home,ident = options
        actual['troops'] = dated_events.retire_resident(game,state,state.officers[ident],home)
        if key == 'sunce':
            dated_events.release_hefei(game, state)
        if key in HEIRS and x['leaders'][owner] == ident:
            heir = game.catalog.ids[pid(HEIRS[key])]
            x['leaders'][owner] = heir
            state.officers[heir].loyalty = 100
            officer_relations.apply_faction(game,state,owner)
        game._reconcile_factions(state)
    elif key == 'xuyou':
        home,ident = options
        officer = state.officers[ident]
        transfer_officers(home.roster,state.cities['yingchuan'].roster,[ident])
        officer.faction_id = 'wei'
        officer.loyalty = 75
        officer_relations.apply(game,state,ident)
        x['officer_actions'][str(ident)] = state.turn
        spirit = -5
    elif key in SURRENDER:
        diplomacy._accept_surrender(game,state,'wei',owner,[c for c in state.cities.values() if c.owner==owner])
    elif key in RAIDS:
        city.grain -= city.grain * RAIDS[key] // 100
    elif key == 'jin':
        ident = game.catalog.ids[pid(345)]
        previous = x['leaders']['wei']
        if previous != ident:
            state.officers[previous].loyalty = min(state.officers[previous].loyalty,99)
            x['leaders']['wei'] = ident
            state.officers[ident].loyalty = 100
            officer_relations.apply_faction(game,state,'wei')
    elif key == 'steppe':
        east = state.cities['east_xianbei']
        # Separate the eastern levy from the main muster without creating troops.
        split = min(city.reserves//3, max(0,99999-east.reserves))
        city.reserves -= split
        domestic.add_reserves(game,state,east,split,morale_value=before[2])
        actual['troops'] = split
    if options and len(sides)==2 and diplomacy.KEY in x and key not in SURRENDER:
        delta = 10 if key in FRIENDLY else -8
        old = diplomacy.relation(state,*sides)
        actual['relation'] = diplomacy._change_relation(state,*sides,delta)-old
    unit = x.get('domestic',{}).get('cities',{}).get(city.id)
    if unit and city.owner==owner:
        unit['morale'] = min(100,max(0,unit['morale']+spirit))
    actual.update(gold=city.gold-before[0], grain=city.grain-before[1],
                  morale=domestic.morale(state,city.id)-before[2])
    x.setdefault(RECEIPTS,{})[s.kind]=state.turn
    game._emit_event(state,s.kind,city_ids=[c for c,_ in s.seats],factions=sides,
                     person_ids=[p for p,_,_ in s.cast],details=actual,audience='world')
    game._note(state,s.title[0] if options else s.alternative[0])


def validate(catalog,state,receipts):
    active = receipts.keys() & STORIES.keys()
    if not active:
        if REPRIEVES in state.extension:
            raise ValueError('Orphaned historical reprieve')
        return
    choices = decisions(state)
    expected = {pid(num):receipts[kind(key)] for key,num in DEATH.items()
                if choices.get(kind(key))=='diverge' and state.extension.get('lifespan')!='none'}
    saved = state.extension.get(REPRIEVES)
    if ((expected or REPRIEVES in state.extension) and
            (not expected or saved != expected or any(type(v) is not int for v in saved.values()))):
        raise ValueError('Invalid historical reprieve')
    if choices.keys() != active or any(v not in ('record','diverge') for v in choices.values()):
        raise ValueError('History choice ledger mismatch')
    for k in active:
        s, turn = opening_story(STORIES[k],catalog), receipts[k]
        if s.key == 'longzhong' and not longzhong_city(state, turn):
            raise ValueError('Longzhong requires a completed third visit')
        stamp = catalog.data['start_year']*12 + catalog.data['start_month']-1 + (turn-1)//3
        if (not s.start <= stamp < s.start+s.months or not _parent_ok(s,receipts,choices,catalog)
                or any(c not in catalog.map_cities or f not in catalog.factions for c,f in s.seats)
                or any(p not in catalog.ids for p,_,_ in s.cast)):
            raise ValueError('Invalid chapter prerequisites')
        for parent in (kind(PARENTS.get(s.key,'')),EXISTING.get(s.key)):
            if parent in receipts and receipts[parent] > turn:
                raise ValueError('Reversed history chapters')


def valid_details(s,d):
    if (d.keys()!=FIELDS or d['branch'] not in ('record','diverge')
            or any(type(d[k]) is not int for k in FIELDS-{'branch'})):
        return False
    if d['branch']=='diverge':
        return (-COST <= d['gold'] <= 0 and d['grain']==d['relation']==d['troops']==0
                and 0<=d['morale']<=4)
    if s.key in ('zhuo', 'guangyang'):
        low, high = sorted((0, SPIRIT[s.key]))
        return low <= d['morale'] <= high and all(d[k] == 0 for k in FIELDS - {'branch','morale'})
    if s.key == 'zoujing':
        return 0 <= d['relation'] <= 10 and all(d[k] == 0 for k in FIELDS - {'branch','relation'})
    if s.key in ('xiyu','pallava','zhoumu'):
        return all(d[k] == 0 for k in FIELDS - {'branch'})
    if s.key == 'longzhong':
        return 0 <= d['relation'] <= 10 and d['gold'] == d['grain'] == d['troops'] == d['morale'] == 0
    if s.key == 'ganlu' and not SPIRIT['ganlu'] <= d['morale'] <= 0:
        return False
    if len(set(side for _,side in s.seats)) == 1 or s.key in SURRENDER:
        if d['relation'] != 0:
            return False
    elif s.key in FRIENDLY:
        if not 0 <= d['relation'] <= 10:
            return False
    elif not -8 <= d['relation'] <= 0:
        return False
    return (d['gold']==0 and -100<=d['morale']<=100
            and 0<=d['troops']<=99999 and (s.key in DEATH or s.key=='steppe' or not d['troops'])
            and d['grain']<=0 and (s.key in RAIDS or not d['grain']))

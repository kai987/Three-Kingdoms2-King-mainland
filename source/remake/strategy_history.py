"""Chapter inspection and optional follow-ups. No state writes while browsing."""
from . import command_books, history_arc as arc, officer_relations, succession
from .history_stories import STORIES
from .strategy import check, check_keys, report


def overview(game,state):
    owner = state.player
    leader = state.extension['leaders'].get(owner)
    living = [i for i,o in state.officers.items() if o.alive and o.faction_id==owner]
    heirs = succession.family_priorities(state,leader,living)
    result = dict(heirs=[[i,heirs[i]] for i in sorted(heirs, key=lambda i: (heirs[i],i))], chapters=[])
    if (game.catalog.data.get('main_scenario') or {}).get('group')=='if':
        return result
    now = state.year*12+state.month-1
    receipts = state.extension.get(arc.RECEIPTS,{})
    choices = arc.decisions(state)
    due = {s.kind:s for s in arc._due(game,state)}
    tasks = state.extension.get('strategy_council',{}).get('tasks',{})
    for story in sorted(STORIES.values(),key=lambda s:s.start):
        if story.key in arc.youzhou.CHAPTERS and not game.catalog.data.get('youzhou_opening'):
            continue
        if story.key == 'pallava' and 'vijayapuri' not in state.cities:
            continue
        if story.key in arc.SOUTH and 'south_xiongnu' not in game.catalog.factions:
            continue
        # Preview the same dated seat used by the event, even before it is due.
        s = due.get(story.kind) or arc.opening_story(story, game.catalog)
        parent = arc.PARENTS.get(s.key)
        parents_ok = arc._parent_ok(s,receipts,choices,game.catalog)
        phase = choices.get(s.kind)
        if not phase:
            if s.start>now:
                phase = 'future'
            elif now>=s.start+s.months:
                phase = 'past'
            elif s.kind not in due or not arc._eligible(game,state,s,choices):
                phase = 'blocked'
            else:
                phase = 'ready' if s.seats[0][1]==owner else 'other'
        seats = [[city,side,city in state.cities and state.cities[city].owner==side] for city,side in s.seats]
        actors = []
        for person,side,ruler in s.cast:
            i = game.catalog.ids.get(person)
            o = state.officers.get(i)
            actors.append([i,side,bool(o and o.alive and o.faction_id==side
                          and (not ruler or state.extension['leaders'].get(side)==i))])
        result['chapters'].append(dict(kind=s.kind, title=list(s.title), start=s.start, span=s.months,
              seats=seats, actors=actors, source=s.source, phase=phase, prerequisite=parents_ok,
              parent=list(STORIES[arc.kind(parent)].title) if parent else None,
              follow=phase=='diverge' and s.seats[0][1]==owner and s.kind not in tasks
                     and state.turn-receipts[s.kind]<=6 and seats[0][2]))
    return result


def order(game,state,home,pool,data):
    if data['action']=='intercede':
        from . import diplomacy
        check_keys(data,'actor','prisoner','captor')
        tie = officer_relations.current(state,data['actor']) if type(data['actor']) is int else None
        check(tie and not tie['blocked'])
        return diplomacy.execute(game,state,dict(action='return_captives',city=home.id,
                    envoy=data['actor'],prisoner=data['prisoner'],target=data['captor']),home.owner,intercede=True)
    if data['action']=='recommend':
        check_keys(data,'actor','candidate')
        actor = game._personnel_actor(state,home,data['actor'])
        tie = officer_relations.current(state,actor.runtime_id)
        check(tie and not tie['blocked'] and state.extension['officer_actions'].get(str(actor.runtime_id))!=state.turn)
        game._attempt_recruitment(state,home,actor,data['candidate'],sponsored=True)
        return
    check_keys(data,'chapter','goal')
    kind, goal = data['chapter'],data['goal']
    check(isinstance(kind,str) and kind in STORIES and goal in ('hold','restore'))
    if goal == 'restore' and 'city_revenue' in state.extension:
        check(state.extension['facilities']['cities'][home.id]['damage'] > 0)
    story = arc.opening_story(STORIES[kind],game.catalog)
    tasks = pool.setdefault('tasks',{})
    check(kind not in tasks and story.seats[0]==(home.id,home.owner)
          and arc.decisions(state).get(kind)=='diverge'
          and state.turn-state.extension[arc.RECEIPTS][kind]<=6 and home.gold>=50)
    command_books.spend(state,home,'strategy')
    home.gold -= 50
    tasks[kind] = dict(start=state.turn,goal=goal,phase='active')


def advance(game,state,pool):
    tasks = pool.get('tasks',{})
    for kind,task in tasks.items():
        if task['phase']!='active':
            continue
        key, owner = arc.opening_story(STORIES[kind],game.catalog).seats[0]
        city = state.cities[key]
        field = 'governance' if task['goal']=='hold' else 'industry'
        row = state.extension['city_development']['cities'][key]
        if city.owner != owner or city.grain<500:
            task['phase']='failed'
            report(state,pool,owner,key,'failed')
        elif state.turn-task['start']>=2:
            from .city_development import LIMITS
            if field=='industry' and 'city_revenue' in state.extension:
                town = state.extension['facilities']['cities'][key]
                gain = min(8,town['damage'])
                town['damage'] -= gain
            else:
                gain = min(4 if field=='governance' else 8,LIMITS[field]-row[field])
                row[field] += gain
            task['phase']='complete'
            report(state,pool,owner,key,task['goal'],gain)


def validate(state,pool,valid):
    tasks = pool.get('tasks',{})
    valid(isinstance(tasks,dict) and tasks.keys()<=STORIES.keys())
    if tasks:
        choices=arc.decisions(state)
        for kind,t in tasks.items():
            valid(isinstance(t,dict) and set(t)=={'goal','start','phase'} and choices.get(kind)=='diverge'
                  and STORIES[kind].seats[0][0] in state.cities and type(t['start']) is int
                  and state.extension[arc.RECEIPTS][kind]<=t['start']<=state.turn
                  and t['start']-state.extension[arc.RECEIPTS][kind]<=6 and t['goal'] in ('hold','restore')
                  and t['phase'] in ('active','failed','complete'))

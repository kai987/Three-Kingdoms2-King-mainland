"""Conservative monthly procurement. No extra books, income or free deliveries."""
from collections import defaultdict
from . import (operations, agriculture, command_books, domestic, fiscal, industry as ind, merchandise as trade, mining,
               payroll, public_works, shipyards, workforce)
from .industry import stock


def commission_mine(state, p, city, batch, free, floor):
    from . import strategic_granary
    # The first accepted site ends the search. Never cache the next order.
    with strategic_granary.quote_commitments(state):
        return _commission_mine(state, p, city, batch, free, floor)


def _commission_mine(state, p, city, batch, free, floor):
    for site in batch.hosts.get(city.id, ()):
        row = p['mining'][site]
        if row['running'] or row['level'] or 'left' in row:
            continue
        plan = mining.project(site, 0)
        # A marginal occurrence may be worth working under blockade. Do not
        # spend the automatic budget when even selling the full seam falls short.
        if not mining.pays_back(site, plan['gold']):
            continue
        # A capital project has a higher ceiling than monthly purchases.
        if (plan['workers'] <= free and plan['gold'] <= min(city.gold//3, city.gold-floor)
                and city.grain >= 2500 + plan['grain'] * plan['turns']
                and fiscal.funded(state, city, plan)):
            mining.operate(state, p, city, site, 'develop_site', batch)
            return True
    return False


def plan(game,state,council):
    p=council[ind.FIELD]
    if p['stage']<7 or p['planned']>=state.turn or state.day!=21:
        return
    p['planned']=state.turn
    ind.synchronize(state,council)
    candidates=defaultdict(list)
    for k,r in p['towns'].items():
        c=state.cities[k]
        if c.owner=='neutral' or not operations.allowed(state,c,'production'):
            continue
        if c.gold>=650 and c.grain>=2500:
            candidates[c.owner].append(k)
    absent=game._march_ids(state)
    metrics=state.extension['city_development']['cities']
    routes=game._known_routes(state)
    links=defaultdict(set)
    ports=defaultdict(set)
    for edge in routes:
        a,b=edge['from'],edge['to']
        if a not in p['towns'] or b not in p['towns']:
            continue
        links[b].add(a)
        if not edge.get('one_way'):
            links[a].add(b)
        if edge['mode']!='land':
            ports[a].add(edge['mode'])
            if not edge.get('one_way'):
                ports[b].add(edge['mode'])
    indexed=ind.incoming(p)
    sources = trade.suppliers(state,p) if 'market' in p else None
    labor = workforce.index(state, p)
    requested=set(indexed)
    occupied=set()
    busy=set()
    for f in council['fleets'].values():
        occupied.add(f['base'])
        if f['mission']=='rebase':
            occupied.add(f['target'])
        busy.add(f['captain'])
    with agriculture.reading_duty(game,state):
        for owner,keys in sorted(candidates.items()):
            if command_books.remaining(state,owner)<(1 if owner==state.player else 2) or owner in state.extension['pending_succession']:
                continue
            post=domestic.appointments(state,owner)
            gold_floor=max(500,post['policy']['gold_floor'])
            # One industry action per realm per month. Rotate among prosperous towns.
            keys.sort(key=lambda k:(-state.cities[k].gold,k))
            key=keys[(state.year*12+state.month)%len(keys)]
            city=state.cities[key]
            wage=payroll.monthly_due(state,city)
            reserve, grain = (fiscal.floors(state,city,due=wage) if fiscal.enabled(state)
                              else (wage['gold'],wage['grain']))
            if city.gold < gold_floor+200+reserve or city.grain < 2500+grain:
                continue
            budget=city.gold//10
            if fiscal.enabled(state):
                budget=min(budget,city.gold-gold_floor-reserve)
            r=p['towns'][key]
            rank=ind.region(key)[0]
            horse='pack' if key in ind.PONY else 'horses'
            free = workforce.free(state, p, key, labor) if labor else float('inf')
            if 'city_revenue' in state.extension:
                from . import city_revenue
                if city_revenue.surplus(state,city):
                    continue
            if public_works.commission(game, state, city, labor, gold_floor + reserve, 2500 + grain):
                continue
            if labor and commission_mine(state, p, city, labor, free, gold_floor + reserve):
                continue
            if rank and r['mature'] and r['raised']<rank and ind.room(p,key,horse,indexed)>0:
                n=min(budget//36,rank-r['raised'],r['mature'],ind.room(p,key,horse,indexed))
                ind.ranch(state,city,p,r,'raise',n,indexed)
                continue
            if stock(r,'horses') and r['arms'].get('horses',0)<2 and (stock(r,'horses')>1 or not rank):
                ind.issue(state,city,p,r,'horses',1)
                continue
            from . import farmland
            if stock(r,'tools') and metrics[key]['land']<(farmland.limit(game,key) if 'cropland' in metrics[key] else 999):
                ind.issue(state,city,p,r,'tools',1,game=game)
                continue
            if rank and not r['brood'] and not r['mature']:
                ind.ranch(state,city,p,r,'breed',rank,indexed)
                continue
            # A staffed shipyard can sell one surplus fighter to a friendly
            # harbour. No automatic military export from a player's warehouse.
            if (ports[key] and key in occupied and r['yard'] and owner!=state.player
                    and ind.region(key)[3] and not r['works'] and not stock(r,'fighter')
                    and (key,'fighter') not in requested):
                if r['yard']==1 and budget>=300:
                    ind.pay(state,city,r,300)
                    r['yard']=2
                    continue
                plan=shipyards.plans(state,p,key,ports[key],indexed)['fighter']
                if plan['eligible'] and plan['price']<=budget and free>=workforce.workshop('fighter')[1]:
                    shipyards.construct(state,p,city,'fighter',plan,labor)
                    continue
            if ports[key] and key not in occupied and (owner!=state.player or operations.stage(state)<24):
                choice='barge'
                if stock(r,choice) and city.reserves>=120:
                    captain=next((i for i in city.roster.officer_ids if operations.command_id(state,i) and i not in busy
                                  and i not in absent and domestic._working(state,owner,i)),None)
                    if captain is not None and free>=shipyards.CREW:
                        shipyards.commission(state,council,p,city,choice,captain,absent,labor)
                        if labor:
                            labor.field[key]['sailors'] += shipyards.CREW
                        continue
                if r['yard'] and not stock(r,choice) and not any(w['good']==choice for w in r['works']):
                    plan=shipyards.plans(state,p,key,ports[key],indexed)[choice]
                    if plan['eligible'] and plan['price']<=budget and free>=workforce.workshop(choice)[1]:
                        shipyards.construct(state,p,city,choice,plan,labor)
                        continue
            need='horses' if not rank and not r['arms'].get('horses') else 'tools'
            if r['level'] and not r['works']:
                actor=next((i for i in city.roster.officer_ids if i not in absent and domestic._working(state,owner,i)),None)
                if actor is not None:
                    if ind.master(state,city,r,absent):
                        actor=r['master']
                    if p['stage']>=8:
                        product=next((g for g,(level,_,cost,inputs,_) in mining.RECIPES.items()
                            if level<=r['level'] and cost<=budget and free>=workforce.workshop(g)[1] and ind.room(p,key,g,indexed)>0
                            and all(stock(r,m)>=n for m,n in inputs.items())),None)
                        if product:
                            r['master']=actor
                            ind.crafting(game,state,p,city,r,'craft',product,absent,indexed,labor,
                                         coal=product=='iron' and stock(r,'coal')>0)
                            continue
                    missing=next((g for g in ('iron','timber') if not stock(r,g)),None)
                    if not missing and free>=workforce.workshop('tools')[1] and ind.room(p,key,'tools',indexed)>0:
                        r['master']=actor
                        ind.crafting(game,state,p,city,r,'craft','tools',absent,indexed,labor)
                        continue
                    if missing:
                        need=missing
                        if need in ind.materials(p['stage'],key) and ind.room(p,key,need,indexed)>0:
                            ind.gather(state,city,p,r,need,indexed)
                            if sources and city not in sources[need]:
                                sources[need].append(city)
                            continue
            if not stock(r,need) and (key,need) not in requested:
                options=[]
                # Only widen civilian inputs. Retain local military horse
                # procurement, export permissions and the existing action cap.
                nearby = links[key]
                if sources and need != 'horses':
                    nearby = nearby.union(s.id for s in sources[need])
                if sources:
                    from . import civilian_market
                    inbound = civilian_market.incoming(p)
                for src in sorted(nearby):
                    s=state.cities[src]
                    source=p['towns'][src]
                    if (not stock(source,need) or (s.owner==state.player and need not in source['exports'])
                            or operations.stage(state)>=24 and not operations.allowed(state,s,'production')):
                        continue
                    options.extend(trade.quotes(game,state,p,city,s,need,1,indexed,barter=False,batch=labor,
                                                inbound=inbound if sources else None))
                if sources and not options and need == 'iron' and not stock(r,'iron_ore') and (key,'iron_ore') not in requested:
                    for s in sources['iron_ore']:
                        if (s.owner==state.player and 'iron_ore' not in p['towns'][s.id]['exports']
                                or not operations.allowed(state,s,'production')):
                            continue
                        options.extend(trade.quotes(game,state,p,city,s,'iron_ore',1,indexed,
                                                    barter=False,batch=labor,inbound=inbound))
                if sources:
                    options = [q for q in options if q['days'] <= 90]
                if options:
                    best=min(options,key=lambda q:(q['cash']+q['fee'],q['days'],q['source']))
                    if best['cash']+best['fee']+5<=min(120,budget) and best['days']<=90:
                        trade.dispatch(state,p,best,escort=len(best['cargo'][0]['legs'])>1)
                        if labor:
                            for leg in best['cargo']:
                                labor.field[leg['from']]['carriers'] += workforce.shipment(leg['amount'])
                        indexed=ind.incoming(p)
                        requested=set(indexed)
                        continue
            if not r['level'] and budget>=150 and city.gold>=gold_floor+500 and (
                    free>=workforce.workshop('tools')[1] if 'city_revenue' in state.extension
                    else metrics[key]['industry']>=200):
                ind.pay(state,city,r,150)
                r['level']=1
            elif ports[key] and not r['yard'] and budget>=150 and city.gold>=gold_floor+500:
                ind.pay(state,city,r,150)
                r['yard']=1

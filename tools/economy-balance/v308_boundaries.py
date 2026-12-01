"""Exercise physical custody, the next legal order, ownership and restoration."""
from argparse import ArgumentParser
from pathlib import Path

from v308_corridors import advance, prepare
from v308_pairs import restore, write
from remake import city_development, civil_staff, command_books, domestic, facilities, grain_units, logistics, strategic_granary, treasures, transshipment
from remake import transport_capacity as capacity, transport_infrastructure as wharf
from remake.campaign import digest
from remake.errors import GameError

ORIGIN, TARGET = 'fuling','badong'
ROUTE='fuling:badong:river'
OWNER='shu'


def relay(game, quantity):
    s=game.state
    q=wharf.quote(game,s,OWNER,ROUTE,ORIGIN,[quantity],100,automatic=True)
    assert not q['blocked'], q
    wharf.execute(game,s,dict(action='dispatch',id=1,source=ORIGIN,route=ROUTE,
                              batches=[quantity],deadline=100,escort=q['escort']),OWNER)
    return q['escort']


def ordinary(game, person=None):
    s=game.state
    person = person if person is not None else logistics._eligible(game,s,s.cities[ORIGIN],automatic=True)[0]
    job=logistics.dispatch(game,s,dict(source=ORIGIN,target=TARGET,route_mode='river',
        officers=[person],cargo=dict(logistics._empty_cargo(),grain=200)),OWNER)
    return job['officers'][0]


def mixed(saved, reverse=False):
    g=restore(saved,308);s=g.state;s.phase='ai'
    with grain_units.using(s):
        src=s.cities[ORIGIN]
        before=command_books.unspent(s,OWNER)
        if reverse:
            first=ordinary(g)
            second=relay(g,400)
        else:
            first=relay(g,400)
            snap=digest(g.to_dict())
            try:
                ordinary(g,first)
            except GameError:
                assert digest(g.to_dict())==snap
            else:
                raise AssertionError('an officer departed twice')
            second=ordinary(g)
        assert first!=second and capacity.active_count(s,src)==capacity.dispatch_count(s,ORIGIN)==2
        snap=digest(g.to_dict())
        try:
            ordinary(g)
        except GameError:
            assert digest(g.to_dict())==snap
        else:
            raise AssertionError('third order departed')
        raw=command_books.unspent(s,OWNER)
        assert before-raw==2 and raw-command_books.remaining(s,OWNER)==2
        while command_books.can_spend(s,OWNER,'recruit'):
            command_books.spend(s,src,'recruit')
        assert command_books.unspent(s,OWNER)==2
        s.phase='city'
        g.validate(s)
        arrivals=[]
        with wharf.observing(lambda k,r:arrivals.append(r) if k=='terminal' else None):
            for _ in range(12):
                advance(g)
                if not list(wharf.jobs(s)) and not logistics._pool(s)['convoys']:
                    break
        assert arrivals[0]['receipt']['city']==ORIGIN and arrivals[0]['books']==3
        assert not set((first,second)).intersection(g._march_ids(s))
        return dict(escort_ids=[first,second],debited_departure_books=before-raw,held_onward_books=2,
                    duplicate_person_refused=not reverse,third_refused=True,actual_terminal=arrivals[0])


def capture(saved):
    g=restore(saved,308);s=g.state;s.phase='ai'
    with grain_units.using(s):
        person=relay(g,4000)
        s.phase='city'
        advance(g)
        # The actual ship is moving or working; change the destination's flag and
        # move its administrative roster as in a post-conquest controlled fixture.
        source,target=s.cities[ORIGIN],s.cities[TARGET]
        source.roster.officer_ids.extend(target.roster.officer_ids)
        target.roster.officer_ids.clear()
        target.owner='wei'
        logistics.synchronize(g,s)
        wharf.synchronize(g,s)
        domestic.synchronize(g,s)
        civil_staff.synchronize(g,s)
        treasures.synchronize(g,s)
        facilities.synchronize(g,s)
        city_development.synchronize(g,s)
        strategic_granary.synchronize(s)
        transshipment.synchronize(g,s)
        g.validate(s)
        after_capture=g.export_save(compact=True)
        check=restore(after_capture,0)
        assert not wharf.planned_receipts(g,s,OWNER,9)
        assert not wharf.outstanding_books(s,OWNER)
        for _ in range(12):
            advance(g);advance(check)
            assert digest(g.to_dict())==digest(check.to_dict())
            if not list(wharf.jobs(s)):
                break
        pool=s.extension[wharf.POOL]
        job=next(iter(wharf.jobs(s)),None) or pool['history'][-1]
        assert job['balances']['delivery']==0
        assert job['balances']['input']==sum(job['balances'][key] for key in wharf.BALANCES[1:])
        captured=dict(person=person,phase=job['phase'],reason=job['blocked'],terminal=job['terminal'],
                      balance=dict(job['balances']),in_custody=person in g._march_ids(s),reload_equal=True)
        # Independently replay a legal reopening from the same captured state.
        reopened=restore(after_capture,0)
        rs=reopened.state
        rs.cities[TARGET].owner=OWNER
        for module in (logistics,wharf,domestic,civil_staff,treasures,facilities,city_development):
            module.synchronize(reopened,rs)
        strategic_granary.synchronize(rs)
        transshipment.synchronize(reopened,rs)
        reopened.validate(rs)
        for _ in range(24):
            advance(reopened)
            if not list(wharf.jobs(rs)):
                break
        finished=rs.extension[wharf.POOL]['history'][-1]
        assert finished['terminal']['city']==ORIGIN and finished['balances']['delivery']==0
        assert person not in reopened._march_ids(rs)
        captured['reopened_return']=finished['terminal']
        return captured,after_capture


def main(out):
    out.mkdir(parents=True,exist_ok=False)
    saved,_=prepare((ORIGIN,TARGET))
    results=dict(wharf_first=mixed(saved),ordinary_first=mixed(saved,True))
    results['capture'],checkpoint=capture(saved)
    write(out/'capture.save.json.gz',checkpoint)
    write(out/'checks.json',results)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)

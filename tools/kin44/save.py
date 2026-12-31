"""Verify a user-supplied Guandu save in memory only. No campaign data is published."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from remake import households, marriage_negotiation, officer_bonds, succession
from remake.session import CampaignSession


def inspect(path):
    plan = json.loads(Path('docs/verification/kin44/plan.json').read_text())
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == plan['save']['sha256']
    session = CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
    session.load_save(json.loads(raw),session.revision)
    rows = []
    while True:
        game = session.game
        state = game.state
        assert state.turn <= 164
        if state.phase == 'city':
            before = session.export_save(compact=True)
            _, places, _ = households._household_index(state)
            house = marriage_negotiation.dynasties(game, state, {'ma_teng','shu'}, places)
            assert [house[k][0] for k in (765,146,655)] == ['kin','sworn','sworn']
            assert not succession.family_priorities(state, 951, [146,655])
            book = households.view(game,state)
            people = {p['key']:p for p in book['candidates']}
            convoy = next((c for c in state.extension['logistics']['convoys'] if 765 in c['officers']),None)
            assert (765 in people) == (convoy is None) == (state.turn == 164)
            rows.append(dict(turn=state.turn, date=[state.year,state.month,state.day],
                             duty=convoy['status'] if convoy else 'home', eligible=765 in people))
            assert session.export_save(compact=True) == before
            if not convoy:
                a = people[765]
                assert a['dynasty'] and a['city']=='fufeng' and not a['wife']
                internal = [b for b in people.values() if b['owner']==state.player and
                            not b['wife'] and households._compatible(a,b)]
                foreign = [b for b in people.values() if b['owner']!=state.player and b.get('dynasty')
                           and not b['wife'] and households._compatible(a,b)]
                rows[-1].update(local_matches=len(internal), political_matches=len(foreign))
                assert (len(internal),len(foreign)) == (12,3)
                # Exercise both orders on independent, disposable in-memory forks.
                terms = book['negotiation']
                def price(other):
                    realm = terms['realms'][other['owner']]
                    affinity = officer_bonds.score(state, a['key'], other['key'])
                    score = marriage_negotiation.political_score(realm,a,other,affinity)
                    return max(0, 1 - score + other['transfer']) * terms['gold']
                bride = min(foreign, key=price)
                offer = dict(direction='receive', gold=price(bride), grain=0, equipment='', city='')
                for partner, options in ((internal[0],{}),(bride,dict(offer=offer))):
                    test = CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
                    test.load_save(before,test.revision)
                    test.command('strategy',dict(city='fufeng',action='marry',first=765,
                                 second=partner['key'],**options),test.revision)
                    pair=test.game.state.extension['households']['couples'][-1]
                    assert pair['parents'] == [765,partner['key']]
                    assert pair['kind'] == ('treaty' if options else 'internal')
                    rows[-1][pair['kind']] = True
                assert session.export_save(compact=True) == before
                break
        command = {'city':'end_turn','ai':'ai','arrivals':'arrivals'}[state.phase]
        session.command(command,{'turn':state.turn} if command=='ai' else {},session.revision)
    assert raw == path.read_bytes()
    return rows


if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))

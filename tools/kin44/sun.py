"""Replay the late Guandu save without writing campaign data to disk."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import households, marriage_negotiation as treaty, officer_bonds, succession
from remake.session import CampaignSession


def inspect(path, phase):
    plan = json.loads(Path('docs/verification/kin44/sun-plan.json').read_text())
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == plan['save']['sha256']
    session = CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
    session.load_save(json.loads(raw), session.revision)
    before = session.export_save(compact=True)
    game = session.game
    state = game.state
    assert (state.turn, state.player, state.extension['leaders']['wu']) == (237, 'shu', 556)
    with patch.object(succession, 'family_index', wraps=succession.family_index) as scan:
        book = households.view(game, state)
        assert scan.call_count == 1
    people = {p['key']: p for p in book['candidates']}
    a, b = people[951], people.get(564)
    assert a['wife'] and a['ruler'] and (a['used'], a['limit']) == (2, 8)
    assert session.export_save(compact=True) == before
    result = dict(turn=state.turn, ruler=556, available=b is not None, scans=scan.call_count)
    if phase == 'before':
        assert b is None
    else:
        assert phase == 'after'
        assert b['owner'] == 'wu' and b['uncommissioned'] and b['role'] == 'close'
        terms = book['negotiation']
        affinity = officer_bonds.score(state, 951, 564)
        score = treaty.political_score(terms['realms']['wu'], a, b, affinity) - b['transfer']
        gold = max(0, 1 - score) * terms['gold']
        offer = dict(direction='receive', gold=gold, grain=0, equipment='', city='')
        session.command('strategy', dict(city=a['city'], action='marry', first=951, second=564,
                                         secondary=True, offer=offer), session.revision)
        session.load_save(session.export_save(compact=True), session.revision)
        game = session.game
        state = game.state
        pairs = state.extension['households']['couples']
        pair = pairs[-1]
        assert pair['parents'] == [951, 564] and pair['kind'] == 'treaty' and pair['secondary']
        assert any(p['parents'] == [951, 791] and not p['secondary'] and 'ended' not in p for p in pairs)
        assert state.extension['women_debut']['564'] == dict(city=a['city'], owner='shu')
        assert state.officers[564].faction_id is None
        assert not any(p['owner'] == 'wu' for p in households._candidates(game, state))
        result.update(role=b['role'], secondary=True, score=score, gold=gold, fee=terms['fee'],
                      uncommissioned=True, reloaded=True)
    assert raw == path.read_bytes()
    return result


if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1]), sys.argv[2]), indent=2))

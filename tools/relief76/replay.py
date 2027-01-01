"""Private, offline Guandu regression. Save only the result of the single AI order."""
import hashlib
import json
import sys
from pathlib import Path
from remake.session import CampaignSession
from remake.compact_save import unpack
from remake.campaign import canonical

def load(data):
    s = CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
    s.load_save(json.loads(data), 0)
    return s

def digest(b):
    return hashlib.sha256(b).hexdigest()

def main(source, target):
    data = source.read_bytes()
    assert digest(data) == '5393e3d4334e7b4dd2291ef2ccf5d8ca05876a3a7144e9433d7a94c0f3d3415d'
    s = load(data)
    st = s.game.state
    assert (st.phase, st.turn, st.rng.draws) == ('ai', 55, 4311)
    s.command('ai', {'turn': 55}, s.revision)
    st = s.game.state
    assert (st.phase, st.turn, st.rng.draws) == ('arrivals', 56, 4398)
    assert st.completed_ai_turns.count(55) == 1
    saved = s.export_save(compact=True)
    raw = json.dumps(saved, ensure_ascii=False, separators=(',', ':')).encode()
    copy = load(raw)
    assert copy.export_save(compact=True) == saved
    rev = copy.revision
    copy.command('ai', {'turn': 55}, rev)
    assert copy.revision == rev and copy.export_save(compact=True) == saved
    v = copy.command('arrivals', {}, rev)
    assert v['game']['phase'] == 'city'
    offers = v['catalog']['disaster_advice']
    assert len(offers['items']) == 6 and offers['remaining'] == 35
    # Compare resuming directly after control changes with a fresh reload.
    for seat in ('observer', 'yuan_shao'):
        copy.command('observer_control', {'faction': seat}, copy.revision)
    copy.command('end_turn', {}, copy.revision)
    checkpoint = json.dumps(copy.export_save(compact=True)).encode()
    restored = load(checkpoint)
    for session in (copy, restored):
        session.command('ai', {'turn': 56}, session.revision)
        assert (session.game.state.turn, session.game.state.phase) == (57, 'arrivals')
    assert copy.export_save(compact=True) == restored.export_save(compact=True)
    assert source.read_bytes() == data
    if target.exists():
        assert target.read_bytes() == raw
    else:
        with target.open('xb') as f:
            f.write(raw)
    print('source sha256', digest(data))
    print('continuation sha256', digest(raw))
    print('canonical state sha256', digest(canonical(unpack(saved)['state']).encode()))
    print('ai 55 -> arrivals 56, RNG draws 4311 -> 4398, completed once, reload and duplicate OK')
    print('copy only: arrivals -> city, 6 proposals, 35 books')
    print('copy only: observer -> player, AI 56, live and reload saves equal at arrivals 57')

if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))

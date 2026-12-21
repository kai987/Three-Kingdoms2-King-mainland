"""Replay the full 208-10 world from the repository root with PYTHONPATH=source."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from remake import diplomacy
from remake.session import CampaignSession


def main():
    session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
    session.command('new', dict(faction='observer', seed=2026, full_world=True), 0)
    initial = {city.owner for city in session.game.state.cities.values()} - {'neutral'}
    pairs = list(combinations(sorted(initial), 2))
    for step in range(7):
        if step:
            session.command('observe_turn', {}, session.revision)
        state = session.game.state
        scores = Counter(diplomacy.relation(state, *pair) for pair in pairs)
        print(state.turn, state.phase, scores)
        if step:
            saved = session.export_save(compact=True)
            session.load_save(saved, session.revision)
            assert saved == session.export_save(compact=True)
            print(sha256(json.dumps(saved, sort_keys=True, ensure_ascii=False).encode()).hexdigest())


if __name__ == '__main__':
    main()

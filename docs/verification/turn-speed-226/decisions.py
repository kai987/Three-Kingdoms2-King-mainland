"""Compare ordered decisions and battle results outside the timing window."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

from measure import CASES, HERE, LAB


def record():
    sys.path.insert(0, str(Path.cwd()/'source'))
    sys.path.insert(0, str(HERE.parent/'map-225'))
    from check import CampaignSession, RULES, SEED
    from remake import diplomacy_ai, strategic_ai, tactical_ai
    from remake.campaign import Campaign
    stream = []

    def append(kind, *values):
        # Encode now. Later orders can mutate a returned plan.
        stream.append((kind, json.dumps(values, ensure_ascii=False, separators=(',', ':'))))

    def tap(obj, attr, observe):
        method = getattr(obj, attr)

        def call(*args, **kwargs):
            observe(args, None, True)
            result = method(*args, **kwargs)
            observe(args, result, False)
            return result

        stack.enter_context(patch.object(obj, attr, call))

    def settle(args, _, before):
        if before:
            b = args[1].battle
            append('settle', b['id'], b['target'], b['outcome'], b['attackers'], b['defenders'])

    with ExitStack() as stack:
        tap(Campaign, '_expanded_settle', settle)
        tap(strategic_ai.StrategicAI, 'plan',
            lambda a, r, before: None if before else append('plan', a[1], r))
        tap(diplomacy_ai, 'orders',
            lambda a, r, before: None if before else append('diplomacy', a[1], r))
        tap(tactical_ai, 'choose_action',
            lambda a, r, before: None if before else append('action', a[1]['id'], a[2], r))
        for scene, full in CASES:
            s = CampaignSession([Path('game/data/campaigns')/(scene+'.json')], record_journal=False)
            s.command('new', dict(**RULES, faction='observer', seed=SEED, full_world=full), 0)
            s.load_save(json.loads((LAB/(scene+'.json')).read_bytes()), s.revision)
            for _ in range(3):
                stream.clear()
                s.command('observe_turn', {}, s.revision)
                counts = {k: sum(t == k for t, _ in stream) for k in ('diplomacy','plan','action','settle')}
                print(json.dumps(dict(scene=scene, turn=s.game.state.turn, counts=counts,
                    sha256=hashlib.sha256(json.dumps(stream).encode()).hexdigest())), flush=True)


def verify(folder):
    base, new = [(folder/(v+'-decisions.jsonl')).read_bytes() for v in ('base','new')]
    assert base == new
    rows = [json.loads(line) for line in base.splitlines()]
    assert [(r['scene'], r['turn']) for r in rows] == [(s,t) for s,_ in CASES for t in (2,3,4)]
    totals = {k:sum(r['counts'][k] for r in rows) for k in rows[0]['counts']}
    assert min(totals.values()) > 0
    print(totals)


if __name__=='__main__':
    if len(sys.argv)>1:
        verify(Path(sys.argv[1]))
    else:
        record()

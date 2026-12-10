"""Stop an actual July city-offer generator while its pricing scopes are live."""
from contextlib import ExitStack
from unittest.mock import patch
from remake import strategic_granary, travel
from remake.session import CampaignSession

s = CampaignSession([Path('game/data/campaigns/227-02.json')], record_journal=False)
s.load_save(json.loads(Path('/tmp/pilot.json').read_bytes()),0)
before = s.export_save()
revision = s.revision
original = tc.Pass._city_routes
seen = []
class StopProbe(RuntimeError):
    pass

def interrupt(owner, *args, **kw):
    iterator = original(owner,*args,**kw)
    try:
        for candidate in iterator:
            assert travel._roster_read.get()[1] is owner.state
            assert strategic_granary._planning_books.get()[0] is owner.state
            seen.append((owner, candidate.channel))
            iterator.throw(StopProbe('test interruption at first actual yield'))
            raise AssertionError('exception was swallowed')
        yield from ()
    finally:
        iterator.close()

with patch.object(tc.Pass,'_city_routes',interrupt):
    try:
        s.command('observe_turn', {}, revision)
    except StopProbe:
        pass
    else:
        raise AssertionError('no live generator intercepted')
assert len(seen)==1 and seen[0][0].lane_reasons is None
assert travel._roster_read.get() is None and strategic_granary._planning_books.get() is None
assert s.export_save()==before and s.revision==revision
json.dumps(dict(channel=seen[0][1],checkpoint_checksum=before['checksum'],restored_context=True))

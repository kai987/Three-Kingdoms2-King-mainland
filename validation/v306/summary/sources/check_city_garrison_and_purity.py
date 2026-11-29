"""Read actual famine debits and verify observation-off world/RNG equivalence.

Pass the development worktree, one sealed natural arm directory, and output.
The command sequence and all comparison hashes come from that arm.
"""
import argparse
from collections import Counter
import hashlib
from inspect import getsourcelines
import json
from pathlib import Path
import sys
from time import monotonic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('developer', type=Path)
    parser.add_argument('arm', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    developer, arm = args.developer.resolve(), args.arm.resolve()
    sys.path[:0] = [str(developer/'source'), str(developer/'tools/economy-balance')]
    from remake import city_economy
    from remake.march_core import backend_status
    from v3052_probe import command_row, open_game
    from v305_observe import strategy
    from v306_run import runtime

    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    given = json.loads((arm/'execution.json').read_bytes())
    actual_identity = runtime()
    assert given['status']=='complete' and given['case']['family']=='natural'
    assert backend_status()['engine']=='rust'
    assert all(actual_identity[k]==given['runtime'][k] for k in ('source','game','native_sha256','hash_seed'))
    assert sha(arm/'opening.save.json.gz')==given['files']['opening.save.json.gz']
    assert len(given['commands'])==72
    fn = city_economy.settle_turn_grain
    lines, first = getsourcelines(fn)
    markers = {text:next(line for line, line_text in enumerate(lines, first) if line_text.strip()==text)
               for text in ('lost = loss(city.reserves)', "state.soldiers['lost'] += lost")}
    watcher = sys.monitoring
    feature = watcher.events.LINE
    tool = 5
    records, pending = [], {}
    command = 0

    def see(code, line):
        local = sys._getframe(1).f_locals
        if line==markers['lost = loss(city.reserves)']:
            state, city = local['state'], local['city']
            ident = (state.turn*10, city.id, city.owner)
            assert ident not in pending
            pending[ident] = dict(commit=command, tick=ident[0], city=city.id, owner=city.owner,
                due=local['required'], missing=local['missing'],
                reserves_before=city.reserves,
                soldiers_before={str(i):state.officers[i].troops for i in local['stationed']})
        elif line==markers["state.soldiers['lost'] += lost"]:
            state, city = local['state'], local['city']
            item = pending.pop((state.turn*10,city.id,city.owner))
            records.append(dict(item, reserves_after=city.reserves, loss=local['lost'],
                soldiers_after={str(i):state.officers[i].troops for i in local['stationed']}))
        else:
            return watcher.DISABLE

    started = monotonic()
    receipts = []
    with strategy(given['case']['strategy']):
        game = open_game(given['case']['scenario'], arm/'opening.save.json.gz')
        watcher.use_tool_id(tool,'tk2-v306-city-starvation')
        watcher.register_callback(tool,feature,see)
        watcher.set_local_events(tool,fn.__code__,feature)
        try:
            for command,known in enumerate(given['commands'],1):
                game.command('observe_turn',{},game.revision)
                hashes=command_row(game,'observe_turn')
                assert all(hashes[k]==known[k] for k in hashes), (arm.name,command,hashes,known)
                receipts.append(hashes)
                assert not pending, pending
        finally:
            watcher.set_local_events(tool,fn.__code__,0)
            watcher.register_callback(tool,feature,None)
            watcher.free_tool_id(tool)
    grouped=Counter((r['tick'],r['city'],r['owner']) for r in records)
    assert all(n==1 for n in grouped.values()), grouped
    args.output.write_text(json.dumps(dict(status='complete',purpose='verification-only, legacy Recorder disabled',
        experiment=arm.name, receipt_sha256=sha(arm/'execution.json'), runtime=actual_identity,
        commands=receipts, actual_garrison_debits=records, wall_seconds=monotonic()-started),
        ensure_ascii=False, indent=2)+'\n')
    print(arm.name,'complete',len(receipts),'pure commands and',len(records),'garrison debt settlements')


if __name__=='__main__':
    main()

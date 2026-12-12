"""Run fault checks and compare each candidate to equally long controls."""
from pathlib import Path
import json
import sys
from analyze import latency
from bench import URLS, session

if __name__=='__main__':
    from remake.campaign import Campaign,Catalog
    game=Campaign(Catalog(Path('game/data/campaigns/184-02.json')),record_journal=False)
    game.command('new',json.loads(Path('docs/benchmarks/experiments/observer-cold-opening.json').read_bytes()),0)
    other=Path(sys.argv[2])
    other.write_text(json.dumps(game.export_save(),ensure_ascii=False,separators=(',',':')))
    july=Path(sys.argv[1])/'735.json'
    trials=latency()
    schedules={}
    for arm,qualified in trials['timing'].items():
        count=100 if qualified else 20
        schedules[count]=schedules.get(count,'AB')+arm
    for arm in 'ABLP':
        for device in ('desktop','touch'):
            session(f'recovery-{device}-{arm}','tools/browser-tests/smoke-supply-view.mjs',URLS[arm],july,device)
    for count,arms in schedules.items():
        for arm in arms:
            session(f'memory-{count}-{arm}','tools/browser-tests/measure-supply-memory.mjs',URLS[arm],july,other,'desktop',str(count))

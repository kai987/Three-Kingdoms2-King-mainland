from collections import Counter
from pathlib import Path
import json
from remake.session import CampaignSession
from remake import civil_staff as staff, households as h
for ix, options in enumerate(json.load(open('build/realm47/options.json'))):
    s=CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
    s.command("new",dict(options,faction="observer",seed=2026,difficulty='normal',lifespan='historical'),0)
    born,conceived,stats={}, {}, Counter()
    for label,owner in [('old','neutral'),('early','wei')]:
        other=CampaignSession([Path('game/data/campaigns/200-01.json')],record_journal=False)
        save=json.loads(Path(f'build/kin52/{label}{ix}.json').read_text())
        other.load_save(save,0)
        assert other.export_save(compact=True)==save
        assert other.game.state.cities['hefei'].owner==owner
        print(ix,label,owner,'roundtrip',flush=True)
    for t in range(77):
        state=s.game.state
        pool=state.extension[h.FIELD]
        city=state.cities['hefei']
        ledger=state.extension['dated_events']
        if t<27:
            assert city.owner=='neutral' and 'hefei' not in ledger
        if t==27:
            governor=state.extension['treasury']['cities']['hefei']['governor']
            print(ix,state.year,state.month,state.day,ledger.get('hefei'),city.owner,governor,city.roster.officer_ids,flush=True)
            assert ledger.get('hefei')=='established' and city.owner=='wei'
            assert governor==955 and city.roster.officer_ids==[955]
        if t>=27:
            assert sum('單騎入合肥' in msg for msg in state.log)<=1
        tick=staff._tick(state)
        for key, child in pool['children'].items():
            if key in born:continue
            i=child['pair']
            mother=pool['couples'][i]['parents'][1]
            assert tick==child['birth']*3+child['birth_phase']==conceived[i]+28,(tick,child)
            born[key]=mother,tick
            stats['births']+=1
        for i, row in enumerate(pool['couples']):
            if 'due' not in row:continue
            start=row['due'][0]*3+row['due'][1]-28
            if conceived.get(i)==start:continue
            assert start==tick or start==tick-1,(start,tick)
            previous=max([v for m,v in born.values() if m==row['parents'][1]],default=None)
            if previous is not None:
                assert start-previous>=6
                stats['repeat']+=1
            conceived[i]=start
            stats['gestations']+=1
        if t in (26,27,28,33,34,35,64,76):
            save=s.export_save(compact=True)
            s.load_save(save,s.revision)
            assert s.export_save(compact=True)==save
            stats['reload']+=1
        if t%10==0 or t==76:
            print(ix,t,len(pool['couples']),dict(stats),flush=True)
        if t<76:
            s.command('observe_turn',{},s.revision)

"""Check generated identity and compact reload in every dated world opening."""
import json
from pathlib import Path
from remake import civil_staff as staff, households
from remake.session import CampaignSession

results = []
for source in sorted(Path('game/data').glob('*/*.json')):
    if source.name == 'index.json':
        continue
    session = CampaignSession([source], record_journal=False)
    session.command('new', dict(faction='realm_saro',full_world=True,households=True,seed=228), 0)
    game = session.game
    state = game.state
    ledger = state.extension['civil_staff']
    assert ledger['schema'] == staff.REGIONAL_SCHEMA
    rng = ledger['rng'].copy()
    compared = 0
    regions = set()
    for number, city in enumerate(sorted(state.cities),1):
        culture = staff._culture(game,city)
        if not culture:
            continue
        regions.add(culture)
        for create,extra in ((staff._recruit_record,()),(households.recruit,(70,))):
            ledger['schema'] = staff.SCHEMA
            old = create(game,state,number,city,*extra)
            ledger['schema'] = staff.REGIONAL_SCHEMA
            new = create(game,state,number,city,*extra)
            assert new['portrait'].startswith('local-'+culture+'-')
            assert all(old[field]==new[field] for field in ('id','gender','profile','origin','specialty'))
            compared += 1
    assert compared and ledger['rng']==rng
    saved = session.export_save(compact=True)
    session.load_save(saved,session.revision)
    assert session.export_save(compact=True)==saved
    results.append(dict(scenario=source.stem, groups=len(regions), pairs=compared,
                        additional_draws=0, compact_reload=True))
    print(results[-1],flush=True)
assert len(results) == 30
Path('docs/verification/frontier-clerks/replay.json').write_text(json.dumps(results,indent=2)+'\n')

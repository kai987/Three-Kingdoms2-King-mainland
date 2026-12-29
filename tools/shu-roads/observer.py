"""Short integration checks in the same monthly pipeline used by players."""
import json
from pathlib import Path

from verify import DATA, SEED, write
from remake.session import CampaignSession
from remake import shu_roads

plan = json.loads(Path('docs/verification/tax-long/plan.json').read_text())
rules = json.loads(Path(plan['rules']).read_text()) | plan['options']
options = dict(rules, taxation=5, fiscal_balance=4, grain_delivery=2, households=True,
    seed=SEED, faction='observer', operational_rules=24, realm_support=True, winter_supply=True,
    officer_bonds=True, civic_affairs=True, full_world=True, terrain_march=True)
samples = {}
for file in ('campaigns/184-02.json','campaigns/234-02.json','supplements/279-11.json'):
    session = CampaignSession([DATA/file], record_journal=False)
    session.command('new',options,0)
    catalog = session.game.catalog
    assert catalog.data['full_world'] and catalog.data['chencang_road']
    assert any(r['id']==shu_roads.ROAD for r in catalog.data['travel_routes'])
    for _ in range(3):
        session.command('observe_turn',{},session.revision)
    state = session.game.state
    assert state.day==1
    # Across processes compare the canonical state, independently of
    # dictionary insertion order in a compressed stream.
    initial = session.export_save()
    save = session.export_save(compact=True)
    session.load_save(save,session.revision)
    assert session.export_save(compact=True)==save
    assert session.export_save()==initial
    samples[file]=dict(reached=[state.year,state.month,state.day],cities=len(state.cities),
                       reviewed=state.extension['civic_affairs']['reviewed'],checksum=initial['checksum'])
    print(file,samples[file],flush=True)
write('observer.json',json.dumps(dict(options=options,samples=samples),ensure_ascii=False,indent=2)+'\n')

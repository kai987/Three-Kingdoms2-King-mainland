"""Check all campaign fingerprints and compare the two sets of live roads."""
from pathlib import Path
from remake import world_campaign, plateau_march
from remake.session import CampaignSession

previous = Path(__file__).parent.parent/'plateau'/'openings.txt'
seeds = previous.read_text().splitlines()
assert len(seeds) == 29
for line in seeds:
    key, count, v5 = line.split()
    s = CampaignSession([Path('game/data/campaigns')/(key+'.json')], record_journal=False)
    base = s.game.catalog
    old = world_campaign.expand(base,s._world_pack,legacy=5)
    new = s.world_catalog(base)
    assert old.sha256 == v5 and new.sha256 != v5
    assert len(new.data['active_cities']) == len(old.data['active_cities']) == int(count)
    roads = old.data['travel_routes']
    updated = new.data['travel_routes']
    assert len(roads)==len(updated)
    changed = set()
    for a,b in zip(roads,updated):
        if a == b:
            continue
        assert a['days'] == b['plateau']['normal'] <= b['days']
        assert a == {**{k:v for k,v in b.items() if k!='plateau'},'days':a['days']}
        changed.add(a['id'])
    assert changed == set(plateau_march.HEIGHTS)
    print(key,count,len(roads),len(changed),v5,new.sha256,flush=True)

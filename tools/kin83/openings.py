"""Export all historical opening placements and replay checks without any save data."""
from pathlib import Path
import csv
import json
import sys

from remake import historical_women as ladies, households, women_debut
from remake.session import CampaignSession, faction_officer_counts


def audit():
    root = Path("game/data")
    index = json.loads((root/"campaigns/index.json").read_text())
    index["catalogs"].extend(json.loads((root/"supplements/index.json").read_text())["catalogs"])
    assert len(index["catalogs"]) == 30
    out = csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['start','world','person','birth','debut','service','death','status','faction','city','spouse','rank','roundtrip'])
    for path in index['catalogs']:
        session = CampaignSession([root/path], record_journal=False, preview_historical_women=True)
        preview = session._scenario_previews()[0]
        for world in (False, True):
            session.command('new',dict(faction='observer',seed=18402,full_world=world,
                historical_women=True,households=True,opening_marriages=1,officer_bonds=True),session.revision)
            state = session.game.state
            cat = session.game.catalog
            if not world:
                # The scenario selection lists core factions before world expansion.
                counts = faction_officer_counts(cat, state)
                assert preview['faction_officers'] == counts, path
                assert preview['serving'] == sum(counts.values()), path
                assert preview['free'] == len(state.extension['free_locations']), path
            original = session.export_save(compact=True)
            session.load_save(original,session.revision)
            assert session.export_save(compact=True) == original, path
            postings = {i:k for k,c in state.cities.items() for i in c.roster.officer_ids}
            couples = state.extension[households.FIELD]['couples']
            for key, name, _, b, d, *_ in ladies.ADDITIONS:
                pid = ladies.PREFIX + key
                i = cat.ids[pid]
                year = int(b.rstrip('?'))
                died = int(d.rstrip('?'))
                assert (i in state.officers) == (year + 13 <= state.year < died), (path,world,key)
                status = 'past' if state.year >= died else 'future'
                owner = city = spouse = rank = ''
                if i in state.officers:
                    p = state.officers[i]
                    assert p.person_id == pid and p.alive
                    pending = state.extension[women_debut.FIELD].get(str(i))
                    if pending:
                        status, owner, city = 'family',pending['owner'],pending['city']
                    elif i in postings:
                        status, owner, city = 'serving',p.faction_id,postings[i]
                        assert state.cities[city].owner == owner
                    else:
                        status,city = 'free',state.extension['free_locations'][str(i)]
                    assert (status=='family') == (state.year < year+15)
                    assert city in state.cities
                    for r in couples:
                        j,w = r['parents']
                        if w != i:
                            continue
                        assert not spouse
                        spouse = state.officers[j].person_id
                        rank = 'side' if r['secondary'] else 'wife'
                        assert not owner or state.officers[j].faction_id in (None,owner), (path,key,owner,spouse)
                out.writerow([Path(path).stem, int(world), name,b,year+13,year+15,d,status,owner,city,spouse,rank,original['checksum']])
        sys.stdout.flush()


if __name__ == '__main__':
    audit()

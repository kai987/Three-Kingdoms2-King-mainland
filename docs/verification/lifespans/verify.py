"""Compare the playable opening with and without the three lifespan estimates."""
import csv
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'source'))
from remake import historical_women, observer, women_debut
from remake.campaign import Campaign
from remake.session import CampaignSession

DATA = ROOT / 'game/data'
CASES = {
    'san14-candidate-0640': (176, 198, 232, 'xiapi'),
    'san14-candidate-0584': (177, 210, 237, 'lujiang'),
    'san14-candidate-0411': (178, 210, 239, 'lujiang'),
}


def opening(session, full):
    base = session.game.catalog
    catalog = historical_women.apply(session.surveyed_catalog(session.world_catalog(base) if full else base))
    game = Campaign(catalog, record_journal=False)
    state = game.state = game._new(observer.SEAT, 2026)
    game.validate(state)
    library = {e['person_id']: e for e in game._expanded_catalog_view(state)['library']}
    roster = {ident: city.id for city in state.cities.values() for ident in city.roster.officer_ids}
    result = {}
    for pid, (birth, _, _, _) in CASES.items():
        ident = catalog.ids[pid]
        entry = library[pid]
        assert catalog.definitions[pid].birth_year == birth
        assert (entry['debut'], entry['service']) == (birth + 13, birth + 15)
        if ident not in state.officers:
            location = '-'
        else:
            assert state.officers[ident].alive
            location = (entry['faction'] or entry['year_state']) + '/' + (roster.get(ident) or entry['location'])
        result[pid] = entry['death'], location
    return result


def main():
    paths = [DATA / filename for group in ('campaigns', 'supplements')
             for filename in json.loads((DATA / group / 'index.json').read_text())['catalogs']]
    assert len(set(paths)) == len(paths) == 30
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['scenario', 'sha256', 'scope', 'diaochan', 'da_qiao', 'xiao_qiao'])
    for path in paths:
        with patch.object(women_debut, 'apply_lifespans'):
            previous = CampaignSession([path], record_journal=False)
        current = CampaignSession([path], record_journal=False)
        base = current.game.catalog
        year = base.data['start_year']
        for full in (False, True):
            before, after = opening(previous, full), opening(current, full)
            row = [path.stem, base.sha256, 'world' if full else 'core']
            for pid, (birth, old, end, city) in CASES.items():
                original, prior = before[pid]
                revised, post = after[pid]
                assert (original, revised) == (old, end), (path, pid, before, after)
                assert (post != '-') == (birth + 13 <= year <= end), (path, pid, after)
                if old < year <= end:
                    assert prior == '-' and post == 'available/' + city, (path, pid, prior, post)
                else:
                    assert prior == post, (path, pid, prior, post)
                row.append(post if prior == post else prior + ' -> ' + post)
            writer.writerow(row)


if __name__ == '__main__':
    main()

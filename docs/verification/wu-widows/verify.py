"""Run once with the previous source on PYTHONPATH, then with the new source."""
import csv
import hashlib
import json
from pathlib import Path
import sys

from remake import historical_women, households, observer
from remake.campaign import Campaign
from remake.session import CampaignSession, faction_officer_counts

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / 'game/data'
DATES = {640: (176, 232), 584: (177, 237), 411: (178, 239)}


def sample(path, full, session, base, revised):
    c = historical_women.apply(session.surveyed_catalog(session.world_catalog(base) if full else base))
    g = Campaign(c, record_journal=False)
    s = g.state = g._new(observer.SEAT, 2026)
    households.configure(g, s)
    households.seed_opening(g, s)
    g.validate(s)
    assert faction_officer_counts(c, s) == faction_officer_counts(c)
    view = g._expanded_catalog_view(s)
    library = {e['person_id']: e for e in view['library']}
    postings = {key: city.id for city in s.cities.values() for key in city.roster.officer_ids}
    row = [path.stem, base.sha256, 'world' if full else 'core']
    expected = []
    for n, (birth, end) in DATES.items():
        pid = f'san14-candidate-{n:04d}'
        key = c.ids[pid]
        entry = library[pid]
        assert (entry['birth'], entry['debut'], entry['service'], entry['death']) == (birth, birth+13, birth+15, end)
        assert (key in s.officers) == (birth + 13 <= s.year <= end)
        if key not in s.officers:
            row.append('-')
            continue
        person = s.officers[key]
        assert person.alive
        if n == 640 and s.year >= 200:
            assert person.faction_id is None and entry['location'] == 'xiapi'
        if n in (584, 411) and s.year >= 211:
            assert person.troops == 0
            if revised:
                assert person.faction_id == 'wu' and postings[key] == 'lujiang'
                assert str(key) not in s.extension['free_locations']
                husband, date = (556, 20004) if n == 584 else (378, 21012)
                assert husband not in s.officers and key not in households._busy(s)
                expected.append((husband, key, 19912, date))
            else:
                assert person.faction_id is None and entry['location'] == 'lujiang'
        row.append((person.faction_id or entry['year_state']) + '/' + (postings.get(key) or entry['location']))
    records = [(*r['parents'], r['opening_date'], r['widowed_date']) for r in view.get('opening_widows', [])]
    assert records == expected
    # Only serving officers have a garrison table entry. Verify troop counts
    # on every actual officer, including the two new zero-troop court posts.
    unchanged = [c.opening_garrisons[0], [(k, p.person_id, p.troops) for k, p in sorted(s.officers.items())],
                 [(k, p.faction_id, postings.get(k)) for k, p in sorted(s.officers.items()) if k not in (410, 583)]]
    fingerprint = hashlib.sha256(json.dumps(unchanged, sort_keys=True).encode()).hexdigest()
    return row + [len(records), fingerprint]


def main():
    files = [DATA / name for group in ('campaigns', 'supplements')
             for name in json.loads((DATA / group / 'index.json').read_text())['catalogs']]
    assert len(set(files)) == len(files) == 30
    baseline = list(csv.reader(Path(sys.argv[1]).read_text().splitlines()))[1:] if len(sys.argv) == 2 else []
    if len(sys.argv) == 2:
        assert len(baseline) == 60
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['scenario', 'input_sha256', 'scope', 'diaochan', 'da_qiao', 'xiao_qiao', 'records', 'unchanged_sha256'])
    for path in files:
        session = CampaignSession([path], record_journal=False)
        for full in (False, True):
            row = sample(path, full, session, session.game.catalog, bool(baseline))
            if baseline:
                previous = baseline.pop(0)
                assert row[:4] == previous[:4] and row[-1] == previous[-1], (previous, row)
                if row[6] == 0:
                    assert row[4:6] == previous[4:6]
            out.writerow(row)
    assert not baseline


if __name__ == '__main__':
    main()

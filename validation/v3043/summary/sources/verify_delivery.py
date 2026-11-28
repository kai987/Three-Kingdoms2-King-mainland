"""Verify V3043 archive checksums and replay the preserved accounting without the engine."""
from argparse import ArgumentParser
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from v3042_verify import relay_stream
from v3043_verify import (check, check_files, city_accounts, content_hash, events, read_json,
                          read_save, safe_path, sha, verify)


EXPERIMENTAL = {
    'transport_capacity', 'transport_capacity_rules_version',
    'transport_coordination', 'transport_coordination_rules_version',
    'transport_infrastructure', 'transport_infrastructure_rules_version',
}


def unpack(root, target):
    manifest = {}
    for line in (root / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        check(name not in manifest, name)
        manifest[name] = digest
    check_files(root, manifest)
    bundles = read_json(root / 'bundle-index.json')
    count = 0
    for item in bundles:
        index = read_json(safe_path(root, item['manifest']))
        archive_path = safe_path(root, item['zip'])
        check(sha(archive_path) == index['sha256'] == item['sha256'], archive_path)
        check(archive_path.stat().st_size == item['bytes'] < 90 * 1024 * 1024, archive_path)
        with ZipFile(archive_path) as archive:
            names = archive.namelist()
            check(len(names) == len(index['files']) == item['files'] and
                  set(names) == set(index['files']), archive_path)
            for name, info in index['files'].items():
                path = safe_path(target, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, path.open('xb') as output:
                    shutil.copyfileobj(source, output)
                check(path.stat().st_size == info['bytes'] and sha(path) == info['sha256'], name)
                count += 1
    return {'files': len(manifest), 'bundles': len(bundles), 'verified_zip_members': count}


def matched_openings(matrix):
    shared = {}
    for case in read_json(matrix / 'completed.json'):
        opening, _, catalog = read_save(safe_path(matrix, case['path']) / 'opening-save.json.gz', case['case'])
        identity = tuple(case['case'][name] for name in ('scenario', 'seed', 'strategy'))
        opening['extension'] = {k: v for k, v in opening['extension'].items() if k not in EXPERIMENTAL}
        digest = content_hash(opening)
        row = shared.setdefault(identity, {'catalog_sha256': catalog, 'domain_sha256': digest, 'groups': []})
        check((row['catalog_sha256'], row['domain_sha256']) == (catalog, digest), identity)
        row['groups'].append(case['case']['group'])
    return [{'scenario': case[0], 'seed': case[1], 'strategy': case[2], **row}
            for case, row in sorted(shared.items())]


def mechanism(root):
    results = []
    for case in read_json(root / 'controlled-lines.json'):
        paths = [root / case[name] for name in ('opening_save', 'terminal_save', 'evidence')]
        for path, key in zip(paths, ('opening_file_sha256', 'terminal_file_sha256', 'evidence_sha256'), strict=True):
            check(sha(path) == case[key], path)
        accounts = city_accounts(read_save(paths[0])[0])
        rows = list(events(paths[2]))
        postings = (r for r in rows if r['event'] == 'city_posting')
        count = 0
        for count, row in enumerate(postings, start=1):
            city, field = accounts[row['city']], row['resource']
            check(count == row['posting_seq'] and city[field] == row['balance_before'], row)
            if field in ('gold', 'grain'):
                check(row['balance_before'] + row['delta'] == row['balance_after'] >= 0, row)
            city[field] = row['balance_after']
        check(accounts == city_accounts(read_save(paths[1])[0]), paths[1])
        final = next(row for row in rows if row['event'] == 'terminal')
        if case['facility_version']:
            [relay] = relay_stream(paths[2]).values()
            balances = relay['accounts']
            observed = (relay['delivery'], balances['meals'], balances['route_loss'], relay['command_books'],
                        relay['escort_days'], (final['reusable_turn'] - 1) * 10)
        else:
            cargo, food = final['cargo_receipt'], final['rations']
            uses = ('cargo_rations', 'cargo_route_loss', 'cargo_weather_loss', 'cargo_delivered',
                    'cargo_returned', 'cargo_abandoned', 'cargo_remaining')
            check(cargo['cargo_dispatched'] + cargo['cargo_received'] == sum(cargo[key] for key in uses), final)
            check(food['loaded'] + food['received'] == food['consumed'] + food['to_cargo'] + food['remaining'], final)
            first = next(row for row in rows if row['event'] == 'departure')
            observed = (cargo['cargo_delivered'], food['consumed'], cargo['cargo_route_loss'], first['command_books'],
                        final['end_tick'], (final['reusable_turn'] - 1) * 10)
        metrics = ('delivery', 'waiting_and_travel_rations', 'route_loss', 'books', 'officer_days', 'reusable_tick')
        check(observed == tuple(case[key] for key in metrics), case['group'])
        results.append({'group': case['group'], 'city_postings': count, **dict(zip(metrics, observed, strict=True))})
    emergency = read_json(root / 'automatic-gate.json')
    event_path = root / emergency['evidence']
    check(sha(event_path) == emergency['evidence_sha256'], event_path)
    [relay] = relay_stream(event_path).values()
    choice = next(row for row in events(event_path) if row['event'] == 'choice')
    check(choice['selected'] and choice['reason'] == 'timely_emergency' and
          relay['delivery_tick'] < choice['original_deadline'] <= choice['direct']['eta'], choice)
    return {'status': 'pass', 'direct_and_relay': results, 'emergency_relay': relay}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive_root', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    summary = args.archive_root / 'summary'
    with TemporaryDirectory(prefix='tk2-v3043-review-') as folder:
        target = Path(folder)
        files = unpack(args.archive_root, target)
        matrix = target / 'raw/matrix'
        for name in ('plan', 'completed'):
            shutil.copyfile(summary / 'checks' / f'matrix-{name}.json', matrix / f'{name}.json')
        starts = matched_openings(matrix)
        rebuilt = target / 'recomputed'
        formal = verify(matrix, read_json(summary / 'checks/protocol.json'), rebuilt)
        tables = {}
        for table in (rebuilt / 'data').glob('*.csv'):
            digest = sha(table)
            check(digest == sha(summary / 'data' / table.name), table.name)
            tables[table.name] = digest
        cases = mechanism(args.archive_root / 'raw/mechanism')
    result = {'status': 'pass', **files, 'matched_openings': starts, 'matrix': formal, 'tables': tables,
              'controlled': cases}
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

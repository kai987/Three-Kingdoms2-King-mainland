"""Compare independent instrumented July calls. Never substitute for full-turn timing."""
import json
from statistics import median
from verify import read, traffic


def fingerprint(sample):
    calls = [{k:v for k,v in c.items() if not k.endswith('_ms')} for c in sample['calls']]
    requests = [{k:v for k,v in b.items() if not k.endswith('_ms')} for b in sample['batches']]
    return calls, requests, sample['quote_sha256'], sample['save'], sample['rng'], sample['view'], sample['turn']


def costs(arm):
    reference = read(f'transfer-736-{arm}')
    records = []
    for i in (1,2,3):
        diag = read(f'recheck-{arm}-{i}')
        assert diag['browser'] == reference['browser'] and diag['input'] == reference['input']
        sample, = diag['samples']
        assert fingerprint(sample) == fingerprint(reference['samples'][0])
        row = traffic([sample])
        records.append(dict(
            **row['routing'], total_call_ms=row['bridge']['request_ms'],
            inclusive_ms=row['inclusive_quote_ms'], assembly_ms=row['route_assembly_ms'],
            quote_ms=row['quote_construction_ms'],
            all_supply_paths_ms=row['all_supply_paths_ms'],
            validation_ms=row['by_kind']['validation']['request_ms']))
    return dict(rows=records, median={k:median(r[k] for r in records) for k in records[0]})


if __name__ == '__main__':
    print(json.dumps({arm:costs(arm) for arm in 'AB'},indent=2))

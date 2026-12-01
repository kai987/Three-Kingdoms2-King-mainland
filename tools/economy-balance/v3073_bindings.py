"""Build the reviewed V3073 binding on demand, outside any game execution."""
from argparse import ArgumentParser
import ast
from copy import deepcopy
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / 'docs/domestic-transfer-eligibility-v3073'
BASE = '22cef809dc0383b495a95d2ecfee7a5e9277c2dc'
PRIOR = 'docs/domestic-transfer-attribution-v3072/protocol.json'
LOGISTICS = 'remake.logistics.'
QUEUE = 'remake.travel.TravelCampaign._queue_march'
MONITORED = {
    LOGISTICS + 'auto_dispatch_city': {
        'candidate': 'source = state.cities[city_id]',
        'floors': "if any(getattr(source, field) < policy['reserve_' + field] for field in _CITY_FIELDS):",
        'floors_passed': 'return _auto_transfer_city(game, state, city_id)',
    },
    LOGISTICS + 'preview': {},
    LOGISTICS + '_auto_transfer_city': {
        'target': 'target=_target(game,state,source,policy)',
        'inbound': "inbound=sum(len(r['officers']) for r in state.extension['travel']['marches']",
        'slots': 'if slots<1:return False',
        'travel': 'quote=game._travel_path(state,source.id,target.id,source.owner,mode)',
        'risk': 'if quote is None or _dangerous(quote,policy):return False',
        'crew': 'if not chosen:return False',
    },
    **{LOGISTICS + name: {} for name in ('_present_count', '_safe_quote', '_eligible', '_rations', '_dangerous')},
    QUEUE: {'created': "route_observation.march(state,row,'departed')"},
}


def git(*args):
    return subprocess.check_output(('git', '-C', str(ROOT), *args))


def read(path):
    return json.loads(Path(path).read_bytes())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def locations(raw):
    def walk(node, prefix=''):
        for item in ast.iter_child_nodes(node):
            if isinstance(item, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                name = prefix + item.name
                if not isinstance(item, ast.ClassDef):
                    yield name, item
                yield from walk(item, name + '.')
    return dict(walk(ast.parse(raw)))


def generate():
    prior_raw = git('show', f'{BASE}:{PRIOR}')
    legacy = json.loads(prior_raw)
    mapped, mappings, monitors, source = [], {}, [], {}
    for spec in legacy['observers']:
        path = spec['file']
        if path not in source:
            old = git('show', f'{BASE}:{path}')
            new = (ROOT / path).read_bytes()
            a, b = old.decode().splitlines(), new.decode().splitlines()
            correspondence = {i + k + 1: j + k + 1
                              for i, j, n in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
                              for k in range(n)}
            source[path] = (sha256(old).hexdigest(), sha256(new).hexdigest(), b, correspondence, locations(new))
        old_hash, new_hash, lines, correspondence, nodes = source[path]
        assert old_hash == spec['sha256'], path
        name = spec['module'] + '.' + spec['qualname']
        node = nodes[spec['qualname']]
        first = min((row.lineno for row in node.decorator_list), default=node.lineno)
        markers = {}
        coordinates = {}
        for old_line, marker in spec['markers'].items():
            new_line = correspondence[int(old_line)]
            assert node.lineno <= new_line <= node.end_lineno and lines[new_line-1].strip() == marker['statement'], name
            markers[str(new_line)] = deepcopy(marker)
            coordinates[old_line] = new_line
        row = dict(spec, sha256=new_hash, first=first, markers=markers, signature=ast.unparse(node.args))
        mapped.append(row)
        mappings[name] = dict(old_sha256=old_hash, new_sha256=new_hash, old_first=spec['first'],
                              new_first=first, markers=coordinates)
        if name not in MONITORED:
            continue
        labels = {}
        for label, target in MONITORED[name].items():
            line, = (i for i in range(node.lineno, node.end_lineno + 1) if lines[i-1].strip() == target)
            labels[label] = line
        monitors.append(dict(row, markers={str(line): dict(statement=lines[line-1].strip(), locals=[])
                                           for line in labels.values()}, labels=labels))
    assert {row['module'] + '.' + row['qualname'] for row in monitors} == set(MONITORED)
    return dict(schema='tk2-v3073-bindings-v1', legacy_protocol_sha256=sha256(prior_raw).hexdigest(),
                observers=mapped, legacy_mapping=mappings, global_observers=monitors)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    path = CONTRACT / 'bindings.json'
    raw = encoded(generate())
    if args.write:
        path.write_bytes(raw)
    elif path.read_bytes() != raw:
        raise SystemExit('Frozen V3073 bindings differ')


if __name__ == '__main__':
    main()

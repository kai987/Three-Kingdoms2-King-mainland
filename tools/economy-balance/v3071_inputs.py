"""Read and authenticate the fixed V307 evidence without executing a campaign."""
from contextlib import contextmanager
import gzip
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path, PurePosixPath
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / 'docs/node-wait-attribution-v3071'
PROTOCOL = CONTRACT / 'protocol.json'
INPUTS = CONTRACT / 'inputs.json'


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def read(path):
    return json.loads(path.read_bytes())


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def rows(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def require(condition, message):
    if not condition:
        raise ValueError(str(message))


def load_module(name, path):
    spec = spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f'Unavailable pinned analysis module: {path.name}')
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def member(block, relative):
    path = PurePosixPath(relative)
    require(not path.is_absolute() and '..' not in path.parts and relative in block['members'],
            ('input outside frozen index', relative))
    absolute = (PurePosixPath(block['root']) / path).as_posix()
    raw = git('show', f"{block['commit']}:{absolute}")
    identity = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
    require(identity == block['members'][relative], ('pinned input differs', absolute))
    return raw


def check_source():
    expected = read(PROTOCOL)['engine']
    for path in ('source', 'game'):
        actual = git('rev-parse', f'HEAD:{path}').decode().strip()
        require(actual == expected[path], ('engine tree differs', path, actual))
    require(not git('status', '--porcelain', '--', 'source', 'game'),
            'Tracked production checkout is dirty')
    return {key: expected[key] for key in ('commit', 'source', 'game')}


@contextmanager
def originals():
    """Materialize only indexed members from the exact original Git object."""
    index = read(INPUTS)
    check_source()
    with TemporaryDirectory(prefix='tk2-v3071-original-') as folder:
        root = Path(folder)
        for block in (index['original_archive'], read(CONTRACT / 'archival-cross-check.json')):
            for path in block['members']:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(member(block, path))
        yield root


def old_reference(name, folder):
    relative = f'summary/sources/{name}.py'
    target = folder / (name + '.py')
    target.write_bytes(member(read(INPUTS)['upstream_v3062'], relative))
    return load_module(name, target)


def archived_analysis(original):
    sources = original / 'summary/sources'
    evaluator = load_module('v307_archived_evaluate', sources / 'evaluate.py')
    formatter = load_module('v307_archived_format', sources / 'v307_observation_format.py')
    protocol = sources / 'protocol.json'
    return evaluator, formatter, read(protocol), sha256(protocol.read_bytes()).hexdigest()

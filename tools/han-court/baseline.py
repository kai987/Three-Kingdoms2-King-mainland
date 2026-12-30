"""Run at the frozen revision with PYTHONPATH=source. Keep old saves out of git."""
import hashlib
import json
from pathlib import Path
from remake.campaign import Catalog
from remake.session import CampaignSession

DATA = Path('game/data')
OUT = Path('build/han-court/legacy')


def paths():
    return [DATA / f for group in ('campaigns', 'supplements')
            for f in json.loads((DATA / group / 'index.json').read_bytes())['catalogs']]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def summary(game):
    state = game.state
    return dict(ruler=state.extension['leaders']['han'],
                ownership=digest(json.dumps(sorted((k, c.owner) for k, c in state.cities.items())).encode()),
                troops=sum(o.troops for o in state.officers.values() if o.faction_id == 'han'),
                henan=sorted(state.cities['henan'].roster.officer_ids))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    data = dict(inputs={}, saves={})
    for path in paths():
        base = Catalog(path, playable=True)
        data['inputs'][path.stem] = [digest(path.read_bytes()), base.sha256]
        if 'han' not in base.factions:
            continue
        for full in (False, True):
            session = CampaignSession([path], record_journal=False)
            session.command('new', dict(faction='han', seed=18402, full_world=full), 0)
            raw = json.dumps(session.export_save(), sort_keys=True).encode()
            key = path.stem + ('-world' if full else '-core')
            (OUT / (key+'.json')).write_bytes(raw)
            data['saves'][key] = dict(sha256=digest(raw), **summary(session.game))
    print(json.dumps(data, indent=2, sort_keys=True))

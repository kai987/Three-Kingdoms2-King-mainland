"""Matched corridor observations from one official save, including actual meals and returns."""
import argparse
import gzip
import json
from contextlib import ExitStack
from pathlib import Path
from common import Catalog, HeadlessCampaign, ROOT
from remake import grain_units, logistics, logistics_strategy, transport_capacity
from remake import transport_coordination as scheduler, transport_infrastructure as wharf
from remake.campaign import digest

LINES = (('fuling','badong'), ('cangwu','nanhai'), ('wei','dongjun'))


def write(path, data):
    raw=json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    path.write_bytes(gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw+b'\n')


def engine():
    return HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/227-02.json'),record_journal=False)


def opening(faction='observer'):
    g=engine()
    config=json.loads((ROOT/'docs/personnel-competition-v3075/opening.json').read_text())
    g.command('new',dict(config,faction=faction,seed=2026,transport_infrastructure_rules_version=0),0)
    assert 'personnel_reservation_rules_version' not in g.state.extension
    return g


def restore(saved,version):
    g=engine()
    g.load_save(saved,0)
    if version:
        wharf.initialize(g,g.state,version)
    g.validate(g.state)
    return g


def natural(out, version):
    g=opening()
    saved=g.export_save(compact=True)
    out.mkdir(parents=True,exist_ok=False)
    write(out/'opening.json.gz',saved)
    g=restore(saved,version)
    cities={k for pair in LINES for k in pair}
    rows=[]
    def event(kind,row):
        if (kind=='city_meal_settled' and row['city'] in cities or
                kind in ('dispatch','dispatch_failed','receipt') and row.get('target') in cities or
                kind in ('departure','delivery','terminal','choice','ai_route','ai_committed') and
                (row.get('source') in cities or row.get('target') in cities or 'chain' in row)):
            rows.append(dict(event=kind,**row))
    with wharf.observing(event),scheduler.observing(event),logistics_strategy.observing(event),transport_capacity.observing(event):
        for _ in range(12):
            g.command('observe_turn',{},g.revision)
            rows.append(dict(event='state',turn=g.state.turn,rng=g.to_dict()['rng'],world=digest(g.to_dict())))
    write(out/'events.json.gz',rows)
    write(out/'terminal.json.gz',g.export_save(compact=True))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('version',type=int)
    a=p.parse_args()
    natural(a.output,a.version)

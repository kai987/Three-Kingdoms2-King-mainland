"""Compare deployed river contacts with the pre-valley surveys."""
import csv
import json
from terrain import OUT

REPORT = OUT.parent/'river-oil'


def registered(junctions=True):
    interfaces = json.loads((OUT/'interfaces.json').read_text())
    delta = json.loads((REPORT/'changes.json').read_text())
    for table in ('arcs','shapes'):
        interfaces[table].update(delta[table])
    interfaces['curves'] = delta['curves']
    coast = json.loads((OUT.parent/'estuary/interfaces.json').read_text())
    for table, values in coast.items():
        interfaces.setdefault(table,{}).update(values)
    if junctions:
        delta = json.loads((OUT.parent/"court58"/"junctions.json").read_text())
        interfaces["arcs"].update(delta)
        for key in delta:
            interfaces["curves"].pop(key, None)
        hebei=OUT.parent/'river64'
        interfaces['shapes'].update(json.loads((hebei/'shapes.json').read_text()))
        surface=json.loads((hebei/'surface.json').read_text())
        for key,values in surface.items():
            interfaces['surface'][key]=sorted(interfaces['surface'][key]+values)
    return interfaces


def matches():
    # Keep all 186 original witnesses accounted for. The 409 Fei contact
    # is now inland. The two western halves still have to match the survey.
    changes = {'409':None,'735':'1147','952':'1148'}
    count = 0
    for row in csv.DictReader((OUT/'rivers.tsv').read_text().splitlines(),delimiter='\t'):
        if row['result']!='matched':
            continue
        count += 1
        if row['arc'] in changes:
            assert row['channel']=='980,412:945,381'
            row['arc'] = changes.pop(row['arc'])
            if row['arc'] is None:
                continue
        yield row
    assert count==186 and not changes

"""Opening-specific GIS battlefields. All cached values are read-only."""
from functools import lru_cache
import json
from pathlib import Path

RULE = 'battle_rules_version'
VERSION = 536
SIDES = ('attackers', 'defenders')


@lru_cache(maxsize=1)
def atlas():
    return json.loads((Path(__file__).resolve().parents[2]/'game/config/battle-survey.json').read_text())


def enabled(state):
    return getattr(state, 'extension', {}).get(RULE) == VERSION


def identity(catalog, city):
    data = catalog.data
    date = str(data['start_year']*100 + data['start_month'])
    tables = atlas()['dates']
    if city not in tables.get(date, {}):
        # A founded seat may predate its first registered opening.
        date = min((d for d, rows in tables.items() if city in rows),
                   key=lambda d: (abs(int(d)-int(date)), d), default=None)
        if date is None:
            raise ValueError('No battlefield survey for '+city)
    return 'gis-'+str(tables[date][city])


@lru_cache(maxsize=64)
def field(identity):
    data = atlas()
    key, roads, entries = data['boards'][int(identity[4:])]
    climate, tiles = data['tiles'][key]
    cells = list(map(int,tiles))
    crossings = []
    for i in roads:
        if cells[i] == 3:
            crossings.append(i)
        if i != 294:
            cells[i] = 2
    land = sorted((i for i,t in enumerate(cells) if t in (0,1,2) and i not in roads),
                  key=lambda i: (abs(i%31-15)+abs(i//31-9),i))
    services = tuple(dict(kind=k,x=i%31,y=i//31) for k,i in zip(('hospital','market','armory'),land[6:24:6]))
    return dict(id=identity, classes=tuple(tuple(cells[i:i+31]) for i in range(0,589,31)),
                camp=(15,9), services=services, entries=entries, origin=tuple(map(float,key.split(','))),
                survey=dict(tiles=''.join(map(str,cells)), climate=climate, roads=roads, crossings=crossings))


def approach(catalog, battle, grid, source):
    if not isinstance(source,str) or source not in catalog.map_cities or source==battle['target']:
        raise ValueError('Invalid survey approach')
    vector = grid['entries'].get(source)
    if not vector:
        origin = field(identity(catalog,source))['origin']
        vector = tuple(u-v for u,v in zip(origin,grid['origin']))
    dx,dy = vector
    direction = ('east' if dx>0 else 'west') if abs(dx)*9>=abs(dy)*15 else ('south' if dy>0 else 'north')
    return dict(policy='survey', arrival_city=source, target_map=grid['id'], direction=direction)


@lru_cache(maxsize=256)
def _zone(map_id, direction, side):
    grid = field(map_id)
    x,y = (15,9) if side=='defenders' else dict(north=(15,1),south=(15,17),west=(1,9),east=(29,9))[direction]
    cells = [(i,j) for j in range(max(0,y-3),min(19,y+4)) for i in range(max(0,x-4),min(31,x+5))]
    def priority(p):
        u,v=p
        terrain=grid['classes'][v][u]
        return (int(terrain in (3,4)),abs(x-u)+abs(y-v),terrain!=5,v,u)
    cells.sort(key=priority)
    dry=[p for p in cells if grid['classes'][p[1]][p[0]] not in (3,4)]
    return tuple(dry if len(dry)>=10 else cells)


def zone(record, side):
    cells = _zone(record['target_map'],record['direction'],side)
    xs,ys=zip(*cells)
    points=[dict(x=x,y=y) for x,y in cells]
    return dict(bounds=dict(min_x=min(xs),max_x_exclusive=max(xs)+1,min_y=min(ys),max_y_exclusive=max(ys)+1),
                cells=points, defaults=points)


def plan(catalog,battle,grid,source):
    record=approach(catalog,battle,grid,source or battle['source'])
    positions={}
    for side in SIDES:
        points=zone(record,side)['defaults']
        for unit,point in zip(battle[side],points):
            positions[str(unit['id'])]=point
    return dict(positions=positions,provenance=record)

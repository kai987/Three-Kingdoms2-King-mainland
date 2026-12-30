"""Fit display roads and compile the shared full-world bridge tolls."""
import argparse
from base64 import b64decode
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zlib

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, maximum_filter, minimum_filter

from geographic_grid import GAME, SOURCE, forward, inverse
from build_geography import encode
from geographic_routes import cells, endpoints, parse, resample, route, simplify, stroke

ROOT = GAME.parent
REPORT = ROOT / 'docs/verification/peninsula-atlas'
WIDE = SOURCE / 'road-relief.zlib'


def unpack(encoded, shape):
    raw = np.frombuffer(b64decode(encoded), dtype='u1')
    return np.repeat(raw >> 6, (raw & 63)+1).reshape(shape)


def relief(z):
    # Local range penalizes ridges, relative elevation favours valley floors.
    base = minimum_filter(z, 7)
    slope = maximum_filter(z, 3) - minimum_filter(z, 3)
    return np.clip((z-base)/400 + slope/700, 0, 5)


def pack_wide(file):
    # Same DEM and shoreline as the shipped wide artwork. Only keep one byte
    # per routing cell: sea 0, dry relief 1..126, rivers/lakes with bit 7 set.
    raw = file.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == json.loads((SOURCE/'extent.json').read_text())['grid']
    data = json.loads(raw)
    land = unpack(data['grid']['runs'], (900,936))
    z = np.frombuffer(b64decode(data['levels']), '<u2').reshape(1800,1872)
    weights = 1 + np.rint(25*relief(z[1::2,1::2].astype(float))).astype('u1')
    for start, n in data['additions']:
        weights.flat[start:start+n] |= 128
    WIDE.write_bytes(zlib.compress((weights*land).tobytes(), 9))


def length(line):
    return float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())


def sample(line, field):
    return field[cells(line)]


def smooth(line, valid):
    # Round the corners of the grid search. Check the final, rounded geometry.
    for fraction in (.28, .15):
        u, v = line[:-1], line[1:]
        pts = np.stack((u+fraction*(v-u), v+fraction*(u-v)), axis=1)
        candidate = simplify(np.vstack([line[0], pts.reshape(-1,2), line[-1]]), .12).round(3)
        if valid(candidate):
            line = candidate
    return line


def cost(line, prices):
    return (1 + sample(line, prices).mean()) * length(line)


def reroute(line, allowed, prices, wide=False):
    # Stay near the same historical passes. Lateral freedom increases for
    # roads across the frontier, where the old input often just joined seats.
    if length(line) < 9:
        return line
    y, x = cells(line)
    r = 48 if wide else 9
    top, left = max(0,y.min()-r), max(0,x.min()-r)
    region = np.s_[top:y.max()+r+1, left:x.max()+r+1]
    offset = np.array([left,top])*2
    away = np.ones_like(allowed[region])
    away[y-top,x-left] = False
    price = prices[region] + distance_transform_edt(away)*(.10 if wide else .28)
    try:
        result = route(line[0]-offset,line[-1]-offset,allowed[region],price)+offset
    except ValueError:
        if wide and not allowed[y,x].all():
            raise
        return line
    def valid(p):
        return allowed[cells(p)].all() and allowed[tuple((resample(p,.08)[:,::-1]//2).astype(int).T)].all()
    result = smooth(result, valid)
    if not valid(result):
        return line
    if wide and not allowed[y,x].all():
        return result
    if length(result) > length(line)*(1.36 if wide else 1.18):
        return line
    if cost(result,prices) >= cost(line,prices)*.985:
        # Straight lowland roads need no detour. Retain existing natural bends.
        return line
    return result


def dry_runs(line, dry, prices):
    # Preserve actual ford and pier approaches, including their bank tangents.
    if length(line) < 9:
        return line
    pts = resample(line,.5)
    good = dry[tuple((pts[:,::-1]//2).astype(int).T)]
    if good.all():
        return reroute(line,dry,prices)
    changes = np.flatnonzero(np.diff(np.r_[False,good,False])).reshape(-1,2)
    assembled, start = [], 0
    for a,b in changes:
        if b-a < 19:
            continue
        original = simplify(pts[a:b], .00001)
        segment = reroute(original,dry,prices)
        if segment is original:
            continue
        if start < a:
            assembled.append(simplify(pts[start:a+1], .00001)[:-1])
        assembled.append(segment[:-1])
        start = b-1
    if not assembled:
        return line
    return np.vstack([*assembled, simplify(pts[start:], .00001)]).round(3)


def merge_forks(lines, dry, prices):
    # Merge only departures from the SAME surveyed junction, never unrelated
    # crossing lines. One short common approach ends in a smooth Y-shaped fork.
    junctions = defaultdict(list)
    for tag, p in lines.items():
        if length(p) >= 16:
            for step in (1,-1):
                junctions[tuple(p[::step][0])].append((tag,step))
    forks = []
    reserved = defaultdict(float)
    for hub, entries in sorted(junctions.items()):
        used = set()
        entries.sort(key=lambda row: -length(lines[row[0]]))
        for i,(a,sa) in enumerate(entries):
            if a in used:
                continue
            main = lines[a][::sa]
            for b,sb in entries[i+1:]:
                if b in used or b == a:
                    continue
                branch = lines[b][::sb]
                span = min(21, .4*min(length(main), length(branch)))
                # Compare centre lines at equal distances from the hub.
                def at(p, d):
                    t = np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
                    return np.array([np.interp(d,t,k) for k in p.T]).T
                d = np.arange(1, span+1)
                gap = np.linalg.norm(at(main,d)-at(branch,d),axis=1)
                end = np.flatnonzero(gap > np.minimum(5.5,1.2+.51*d))
                # Never cut through a shared departure at the opposite end.
                split = min(span, (end[0] if len(end) else len(d)),
                            length(main)-reserved[a]-.1, length(branch)-reserved[b]-7.1)
                if split < 6:
                    continue
                def cut(p, distance):
                    t = np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
                    q = at(p,distance).round(3)
                    return np.vstack([p[t<distance-.01],q]), np.vstack([q,p[t>distance+.01]])
                shared, tail = cut(main, split)
                old, rest = cut(branch, split+7)
                if not all(sample(path,dry).all() for path in (old,shared)):
                    continue
                join = np.vstack([shared[-1],at(main,split+2),at(branch,split+4),rest[0]])
                join = smooth(join, lambda p: sample(p,dry).all())
                if not sample(join,dry).all() or length(join)>11:
                    continue
                fresh = np.vstack([shared,join[1:]])
                if cost(fresh,prices) > cost(old,prices)*1.20:
                    continue
                lines[a] = np.vstack([shared,tail[1:]])[::sa]
                lines[b] = np.vstack([fresh,rest[1:]])[::sb]
                forks.append([a,b,round(length(shared),2)])
                reserved[a] = reserved[b] = length(shared)
                used.update((a,b))
                break
    return forks


def survey(atlas):
    roads = json.loads(subprocess.check_output(['node','game/build_map_bridges.cjs','--atlas-paths'],cwd=ROOT))
    tags = {endpoints(parse(d)) for d,v in roads['modes'].items() if v=='land'}
    tags.update(endpoints(parse(d)) for path in roads['roads'] for d in re.split('(?=M)',path) if d)
    reverse = lambda k: ':'.join(k.split(':')[::-1])
    paths = {k:np.array(v,float) for k,v in atlas['paths'].items() if k in tags or reverse(k) in tags}
    assert all(k in paths or reverse(k) in paths for k in tags)
    return paths


def world(atlas):
    sys.path.insert(0,str(ROOT/'source'))
    from remake.world_campaign import additions, ALL_ROUTES
    data = additions(json.loads((GAME/'data/campaigns/208-10.json').read_text()), ALL_ROUTES)
    result = {}
    for row in data['regional_roads']+data['sea_routes']:
        for i,part in enumerate(row['draw']):
            if part['mode'] != 'land':
                continue
            line = np.array(part['points'],float)-[2000,0]
            for index, key in [(0,'from'),(-1,'to')]:
                if row[key] in atlas['cities']:
                    line[index] = (np.array(inverse(*atlas['cities'][row[key]]))-[72,50])*[26,-30]
            result[row['id']+'/'+str(i)] = line
    return result


def bridge_spans(line, relief):
    """One deck per continuous river crossing, excluding sea and open piers."""
    along=np.r_[0,np.linalg.norm(np.diff(line,axis=0),axis=1).cumsum()]
    t=np.linspace(0,along[-1],max(2,int(np.ceil(along[-1]*5))+1))
    pts=np.column_stack([np.interp(t,along,col) for col in line.T])
    x,y=(pts//2).astype(int).T
    pixels=relief[y,x]
    spans=[]
    for a,b in np.flatnonzero(np.diff(np.r_[False,pixels>=128,False])).reshape(-1,2):
        if a==0 or b==len(t) or not pixels[a-1] or not pixels[b]:
            continue
        left,right=max(0,a-6),min(len(t)-1,b+5)
        if spans and left<=spans[-1][1]:
            spans[-1][1]=right
        else:
            spans.append([left,right])
    return [np.vstack([pts[a],line[(along>t[a])&(along<t[b])],pts[b]]).round(3).tolist()
            for a,b in spans]


def build():
    atlas = json.loads((GAME/'map-geography.js').read_text().split('=',1)[1].strip(';\n '))
    grid = unpack(atlas['land'],(512,676))
    z = np.frombuffer(zlib.decompress((SOURCE/'geographic-metres.zlib').read_bytes()),'<u2').reshape(1024,1352)
    prices = relief(z[1::2,1::2].astype(float))
    dry = distance_transform_edt((grid==1)|(grid==2)) > 1
    core = survey(atlas)
    # The narrow island near (502,729) and the three approaches to the
    # ford at (725,529) straddle half-step samples in the SVG bridge survey.
    # Preserve their approach lengths to avoid splitting one bridge into two.
    sensitive = {'298 751:387 853','727 577:758 630','727 577:692 642','820 552:727 577'}
    lines = {k:v if k in sensitive else dry_runs(v,dry,prices) for k,v in core.items()}
    forks = merge_forks(lines,dry,prices)
    wide = np.frombuffer(zlib.decompress(WIDE.read_bytes()),'u1').reshape(900,936)
    terrain = (wide&127).astype(float)/25 + (wide>127)*4
    outer = world(atlas)
    sea = wide==0
    extra = {}
    for k,p in outer.items():
        if ':sea/' in k:
            # Road to the nearest berth, retaining the short terminal pier.
            extra[k] = dry_runs(p, (wide>0)&(wide<128), terrain)
        else:
            extra[k] = reroute(p, ~sea, terrain, True)
            assert not sample(extra[k],sea).any(), k
    forks.extend(merge_forks(extra, (wide>0)&(wide<128), terrain))
    audit = []
    for original, current, weight, ocean in [(core,lines,prices,grid==0),(outer,extra,terrain,sea)]:
        for k,v in original.items():
            p = current[k]
            assert np.allclose(p[[0,-1]],v[[0,-1]]), k
            old, new = (int(sample(x,ocean).sum()) for x in (v,p))
            assert new<=old, (k,old,new)
            audit.append([k,not np.array_equal(v,p),*[round(x,3) for x in
                          (length(v),length(p),cost(v,weight),cost(p,weight))],old,new])
    paths = {k:p.tolist() for k,p in lines.items() if not np.array_equal(p,core[k])}
    frontier = {k:forward(p/[26,-30]+[72,50]).round(3).tolist() for k,p in extra.items()
                if not np.array_equal(p,outer[k])}
    labels = np.zeros_like(grid, dtype=bool)
    for p in lines.values():
        stroke(labels,p,2.4)
    label_cost = (labels*10 + (grid==3)*5).reshape(256,2,338,2).max(axis=(1,3))
    bridges={}
    for key,line in extra.items():
        decks=bridge_spans(line,wide)
        if decks:
            route=key.split('/')[0]
            bridges.setdefault(route,[]).extend(decks)
    days={k:len(v) for k,v in bridges.items()}
    print('World bridges',sum(days.values()),'on',len(days),'routes')
    data = json.dumps(dict(paths=paths,frontier=frontier,bridges=bridges,labels=encode(label_cost,4)),separators=(',',':'))
    print(len(core),len(outer),len(paths),len(frontier),len(forks))
    return {GAME/'land-chart.js': 'globalThis.GameLandChart='+data+';\n',
            ROOT/'source/remake/world_bridges.py': '"""Generated by game/build_land_chart.py. One day per bridge."""\nBRIDGE_DAYS = '+repr(days)+'\n',
            REPORT/'roads.jsonl': ''.join(json.dumps(r)+'\n' for r in audit),
            REPORT/'forks.json': json.dumps(forks,indent=1)+'\n'}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extent',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if args.extent:
        pack_wide(args.extent)
    for path,content in build().items():
        if args.check:
            assert path.read_text()==content,path
        else:
            path.write_text(content)

"""Produce the dated GIS districts, their shared arc register and game projection."""
import json
import time

import cv2
import numpy as np
import shapely as sh
from affine import Affine
from rasterio import features
from contours import trace
from relief import db, dates, fitted, origin, prepare, work, names

def runs(indices):
    if len(indices) == 0:
        return []
    cuts = np.flatnonzero(np.diff(indices)!=1)
    return np.column_stack((indices[np.r_[0, cuts+1]], 1+indices[np.r_[cuts, -1]])).tolist()


def compile_atlas():
    fields = prepare()
    wet = fields[0]
    terrain = cv2.GaussianBlur(fields[1], (0,0), 3)
    weights = (111.195**2/(26*30*4))*np.cos(np.radians(60-(np.arange(len(wet))+.5)/60))
    # Sample the same water layer for exclusion of wet title anchors.
    atlas = dict(arcs=[], shapes=[], dates={}, wet=runs(np.flatnonzero(wet[2::4,2::4]>=8)))
    arc_ids, shape_ids, editions = {}, {}, {}
    captions = dict(db.execute('select id,name from district_shapes'))
    zones = []
    index = []
    for epoch, sites in dates.items():
        key = tuple(sorted(sites.items()))
        if key not in editions:
            started = time.monotonic()
            base = fitted(epoch, *fields)
            arcs, polygons, districts, uses = trace(base, sites, terrain)
            assert set(sites) == set(districts)
            mapped = {}
            for i, arc in enumerate(arcs, 1):
                coords = tuple((arc*32).astype('i4').ravel().tolist())
                if coords not in arc_ids:
                    arc_ids[coords] = len(arc_ids)+1
                    atlas['arcs'].append(coords)
                mapped[i] = arc_ids[coords]
                mapped[-i] = -mapped[i]
            # This is the label anchor index only. Render and pick the original
            # vector rings, including holes and offshore islands, at every zoom.
            labels = features.rasterize([(g, names.index(k)) for k, g in districts.items()],
                                         out_shape=(1050, 1092), transform=Affine(2,0,-312,0,2,-300), dtype='u1')
            # A coastal seat may share a 2-unit label bin with offshore water.
            # Sample that bin at the seat, leaving the vector coastline intact.
            for site, (_, x, y) in sites.items():
                i,j = np.floor(([x,y]+origin)/2).astype(int)
                labels[j,i] = names.index(site)
            edition = {}
            for site, (old, x, y) in sites.items():
                g = districts[site]
                assert g.contains(sh.Point(x,y)), (site, epoch, g.distance(sh.Point(x,y)))
                i,j = np.floor(([x,y]+origin)/2).astype(int)
                assert labels[j,i] == names.index(site), (epoch,site)
                rings = tuple(tuple(mapped[r] for r in ring) for poly in polygons[site] for ring in poly)
                signature = site, rings
                if signature not in shape_ids:
                    shape_ids[signature] = len(zones)
                    # Exclude water using actual 8 samples/unit. Weight by latitude.
                    x0,y0 = np.floor((np.array(g.bounds[:2])+origin)*2).astype(int)
                    x1,y1 = np.ceil((np.array(g.bounds[2:])+origin)*2).astype(int)
                    inside = features.rasterize([g], out_shape=(y1-y0, x1-x0),
                               transform=Affine(.5,0,x0/2-312,0,.5,y0/2-300), dtype='u1')
                    km2 = round(float(((16-wet[y0:y1,x0:x1])*inside).sum(axis=1)@weights[y0:y1])/16)
                    assert km2 > 0
                    zones.append((g, dict(site=site, name=captions[site], version=len(zones), land_km2=km2)))
                    atlas['shapes'].append([rings, km2, runs(np.flatnonzero(labels==names.index(site)))])
                edition[site] = shape_ids[signature]
            editions[key] = edition
            print(epoch, len(sites), len(arcs), len(zones), 'versions', round(time.monotonic()-started, 2), flush=True)
        atlas['dates'][epoch] = editions[key]
        for site, (old,x,y) in sites.items():
            index.append((None, dict(epoch=epoch, site=site, parent=old, version=editions[key][site], x=x, y=y)))
    print('editions', len(editions),'dated sites',len(index),'arcs',len(arc_ids))
    return atlas, zones, index

if __name__ == '__main__':
    atlas, zones, index = compile_atlas()
    (work/'atlas.json').write_text(json.dumps(atlas, separators=(',',':')))
    (work/'parts.json').write_text(json.dumps([[(g.wkb_hex, meta) for g,meta in zones], index]))

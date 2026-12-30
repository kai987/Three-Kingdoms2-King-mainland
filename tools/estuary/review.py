"""Screen every dated shared arc against the unbuffered river axes in geographic coordinates."""
import csv
from collections import defaultdict
import fiona
import numpy as np
import shapely as sh
from hydro import ASIA
from borders import atlas, ed, shape, coords, OUT
from curves import samples

def survey():
    shared=defaultdict(set)
    for date,sites in atlas['dates'].items():
        owners=defaultdict(list)
        for city,key in sites.items():
            for ring in shape(ed,key)[0]:
                for n in ring:
                    owners[abs(n)].append(city)
        for arc,cities in owners.items():
            if len(cities)==2:
                shared[arc,tuple(sorted(cities))].add(date)
    print('registered internal edges',len(shared),flush=True)
    parts=[];keys=[]
    with fiona.open(f'zip://{ASIA.resolve()}!HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp') as ds:
        for r in ds.filter(where='DIS_AV_CMS >= 20',bbox=(60,-10,144,60)):
            path=np.array(r.geometry.coordinates)
            parts.append(sh.LineString((path-[72,50])*[26,-30]))
            keys.append(r.properties['HYRIV_ID'])
    print('raw river segments',len(parts),flush=True)
    tree=sh.STRtree(parts)
    with (OUT/'thin.tsv').open('w') as stream:
        w=csv.writer(stream,delimiter='\t',lineterminator='\n')
        w.writerow('arc left_id right_id periods samples distance_le_1 distance_le_2 median_map_units nearest_hyriv'.split())
        for (arc,pair),periods in sorted(shared.items()):
            ps=samples(coords(ed,arc),.25)
            (_,idx),d=tree.query_nearest(sh.points(ps),all_matches=False,return_distance=True)
            w.writerow([arc,*pair,len(periods),len(ps),sum(d<=1),sum(d<=2),round(float(np.median(d)),3),keys[idx[d.argmin()]]])

if __name__=='__main__':
    survey()

"""Exact SVG control sequences -> deterministic 8-chord GIS approximation per quadratic."""
import json,re
from pathlib import Path
from shapely.geometry import Polygon,LineString,Point
from shapely.validation import explain_validity
from data import keys,rim,sites
out=Path('docs/verification/map-514')
def points(d):
    assert d.count('M')==1,d[:60]
    result=[]
    for op,coords in re.findall('([MLQ])([^MLQZ]+)',d):
        nums=list(map(float,coords.split()))
        if op!='Q':
            result.append(tuple(nums))
        else:
            x,y=result[-1]
            u,v,a,b=nums
            for j in range(1,9):
                i=8-j
                result.append(((i*i*x+2*i*j*u+j*j*a)/64,(i*i*y+2*i*j*v+j*j*b)/64))
    return result

def shapes(paths):
    areas={}
    for key,d in paths.items():
        shape=Polygon(points(d))
        assert shape.is_valid,(key,explain_validity(shape))
        lon,lat=sites[key][3:5]
        assert shape.contains(Point((lon-72)*26,(50-lat)*30)),key
        for old,other in areas.items():
            assert shape.intersection(other).area < 1e-8,(key,old)
        areas[key]=shape
    return areas
if __name__=='__main__':
    g=json.loads((out/'geometry.json').read_text())
    for k,d in g['paths'].items():
        print(k,d.count('M'),d.count('Q'),d.count('L'),round(max(LineString([a,b]).length for a,b in zip(points(d),points(d)[1:])),2) if d.count('M')==1 else '')
    shapes(g['paths'])

"""Sample WGS84 district edges at EQC cell centres. No GIS library required by the client."""
from pathlib import Path
import json
import zlib
import numpy as np
import cv2

HERE=Path(__file__).resolve().parent

def runs(cells):
    return np.flatnonzero(np.diff(np.r_[False,cells.ravel(),False])).tolist()

def read(name):
    features=json.loads((HERE/'config/atlas'/name).read_text())['features']
    canvas=np.zeros((1800,1872),'u1')
    for feature in features:
        geometry=feature['geometry']
        assert geometry['type']=='MultiPolygon'
        canvas.fill(0)
        for polygon in geometry['coordinates']:
            rings=[]
            for ring in polygon:
                xy=np.array(ring)
                xy=(xy-[72,50])*[26,-30]
                vertices=np.rint(xy).astype('int32')
                if np.abs(xy-vertices).max()>.001 or np.any(vertices%2) or np.any(np.diff(vertices,axis=0).all(axis=1)):
                    raise ValueError('Expected cell-aligned survey edges')
                rings.append(vertices)
            cv2.fillPoly(canvas,rings,1)
        yield feature['properties'],canvas[1::2,1::2].astype(bool)

def compile_districts():
    chart=json.loads((HERE/'world-chart.js').read_text().split('=',1)[1].strip(';\n'))
    relief=np.frombuffer(zlib.decompress((HERE/'map-source/road-relief.zlib').read_bytes()),'u1').reshape(900,936)
    occupied=np.zeros_like(relief,bool)
    frontier={}
    for row,cells in read('terrain-districts.geojson'):
        key=row['id']
        lon,lat=chart['sites'][key]
        if key in frontier or not cells[int((50-lat)*15),int((lon-72)*13)] or (cells&(occupied|(relief==0))).any():
            raise ValueError('Invalid frontier geometry for '+key)
        occupied|=cells
        frontier[key]=runs(cells)
    if list(frontier)!=list(chart['districts']):
        raise ValueError('Incomplete frontier survey')
    divisions=[]
    for row,cells in read('divisions.geojson'):
        if (cells&occupied).any() or not cells.any():
            raise ValueError('Invalid county catchment for '+row['id'])
        divisions.append([row['id'],row['parent'],row['epochs'],row['donors'],runs(cells)])
    return dict(frontier=frontier,wet=runs(occupied&(relief>=128)),divisions=divisions)

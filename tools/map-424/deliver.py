"""Re-export the 4.22 archives with current relative widths, keeping modern observations."""
from channels import *
from national_export import export
from shapely.geometry import mapping
import os
from shapely.geometry import Polygon

def deliver():
    export(d,OUT/'national.gpkg')
    prior=Path('build/m422/public')
    collection=read(prior/'water208.geojson')
    rows=collection['features']
    byid={r['properties']['id']:r for r in rows}
    for v in h['items']:
        k=v['id']
        if k=='hun':
            row=copy.deepcopy(byid['han'])
            row['geometry']=mapping(LineString(v['p']))
            prop=row['properties']
            prop.update({key:v.get(key,'') for key in ('id','name','method','evidence','location','note','rank','join','parent','width_note')})
            prop.update(refs='Hun423',urls=h['sources']['Hun423']['url'],width_src='',controls='[]',control_refs='[]',original='[]')
            rows.append(row)
            byid[k]=row
        props=byid[k]['properties']
        props.update(scale=v.get('multiplier',1),lanes=' '.join(v.get('lanes',[])))
        if v.get('widths'):props['widths']=json.dumps(v['widths'],separators=(',',':'))
    save(OUT/'water208.geojson',collection)
    db=OUT/'water208.gpkg'
    db.unlink(missing_ok=True)
    with fiona.Env(OGR_CURRENT_DATE='2024-01-01T00:00:00.000Z'):
        for key in fiona.listlayers(prior/'water208.gpkg'):
            with fiona.open(prior/'water208.gpkg',layer=key) as src:
                schema=src.schema.copy()
                if key=='river':schema['properties'].update(scale='int',lanes='str')
                with fiona.open(db,'w',driver='GPKG',crs=src.crs,layer=key,schema=schema) as dst:
                    if key=='river':
                        dst.writerecords(dict(geometry=r['geometry'],properties=r['properties']) for r in rows if r['properties']['kind']==key)
                    else:
                        dst.writerecords(src)
                        if key=='sources':dst.write(dict(geometry=None,properties=dict(ref='Hun423',**h['sources']['Hun423'])))

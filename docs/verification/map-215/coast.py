"""Reproject Natural Earth 1:10m coastlines onto the registered game sheet."""
from pathlib import Path
from zipfile import ZipFile
from struct import unpack_from
import hashlib
import json
import numpy as np

ARCHIVE = Path('build/m215/coast.zip')
ATLAS = Path('game/config/southern-29.json')
DIGEST = 'bfa04cdbcbef07ef90dfca1dabb48062eca29900a113df0f389303e255484017'
# Island centres, geographic origin and units/degree. No diagonal skew.
TAIWAN = [1155,719,120.97,23.75,32,35,0]
LUZON = [1140,912,121,18.6,25,26,0]
# Anchor to the existing east coast delta, Qiantang, Min and southern Fujian.
# Latitude, row, longitude at column 1104, units per degree longitude.
BANDS = [[23.5,728,119.91,45],[24.7,678,119.78,43],[26.04,621,119.68,40],
         [28.7,543,119.61,38],[30.2,483,119.5,39],[31.4,435,119.5,39]]


def records():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected Natural Earth file')
    with ZipFile(ARCHIVE) as archive:
        data = archive.read('ne_10m_coastline.shp')
    result = {}
    i = 100
    while i < len(data):
        number,length = unpack_from('>ii',data,i)
        i += 8
        kind,left,bottom,right,top,n,count = unpack_from('<i4d2i',data,i)
        if left < 125 and right > 104 and bottom < 33 and top > 13:
            assert kind == 3 and n == 1
            result[number] = np.frombuffer(data,dtype='<f8',count=count*2,offset=i+44+4*n).reshape(-1,2)
        i += length*2
    return result


def project(points,region):
    lon,lat = points.T
    if region == 'east':
        north,y,origin,scale = np.array(BANDS).T
        x = 1104 + (lon-np.interp(lat,north,origin))*np.interp(lat,north,scale)
        return np.column_stack((x,np.interp(lat,north,y)))
    if region == 'vietnam':
        # Gulf tie at the existing western Guangxi border. Keep the Red River
        # front a little inland of the modern delta, especially at its tip.
        x = 387+(lon-105.85)*45
        y = 853-(lat-21.03)*42+np.interp(lon,[106.65,108.3],[0,20])
        delta = np.maximum(0,1-abs(lat-20.23)/.58)*np.clip((lon-105.9)/.3,0,1)
        return np.column_stack((x-4*delta,y-3*delta))
    cx,cy,e,n,sx,sy,_ = TAIWAN if region=='taiwan' else LUZON
    return np.column_stack((cx+(lon-e)*sx,cy+(n-lat)*sy))


def outlines():
    p = records()
    # Omit the modern reclaimed Shanghai bulge and connect to the historic
    # estuary. The framework already fixes the opposite bank in Jiangsu.
    east = np.vstack(([[952,442],[1182,442],[1170,447],[1161,454]],
                     project(p[279][475:2452][::-1],'east'),[[960,732],[952,732]]))
    vietnam = np.vstack(([[330,1040]],project(np.vstack((p[278][6220:],p[3885][1:215])),'vietnam'),
                        [[500,851],[500,812],[330,812]]))
    def islands(region,ids):
        return [project(p[i],region) for i in ids]
    return {
        'east':[east,*islands('east',[1743,1742,1741,1739,224,225,218,1726,1721,1722,196])],
        'vietnam':[vietnam,*islands('vietnam',[1675,1677,1679,1682,1684,1687,1689])],
        'taiwan':islands('taiwan',[205]),
        'luzon':islands('luzon',[172,2460,2461,2462,2463,2464,3651])
    }


def simplify(points,tol):
    start,end=points[0],points[-1]
    d=end-start
    feet=start+np.clip((points-start)@d/max(d@d,1e-12),0,1)[:,None]*d
    distances=np.linalg.norm(points-feet,axis=1)
    i=distances.argmax()
    if distances[i] <= tol:
        return points[[0,-1]]
    return np.vstack((simplify(points[:i+1],tol)[:-1],simplify(points[i:],tol)))


def clip(poly,axis,limit,sign):
    out=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        left,right=(a[axis]-limit)*sign>=0,(b[axis]-limit)*sign>=0
        if left:
            out.append(a)
        if left != right:
            t=(limit-a[axis])/(b[axis]-a[axis])
            out.append([x+(y-x)*t for x,y in zip(a,b)])
    return out


def coastlines():
    shapes=outlines()
    for name,area,window in [
        ('zhejiang-fujian','east',[958,442,1234,646]),
        ('south-fujian','east',[958,646,1088,732]),
        ('tonkin','vietnam',[342,818,500,1024]),
        ('old-strait','taiwan',[1104,642,1124,758]),
        ('taiwan','taiwan',[1124,642,1196,790]),
        ('luzon','luzon',[1074,884,1200,1024])
    ]:
        rings=[]
        for i,points in enumerate(shapes[area]):
            poly=simplify(points,.92 if i==0 else .68).tolist()
            for j,v in enumerate(window):
                poly=clip(poly,j%2,v,1 if j<2 else -1)
            if len(poly)>2:
                rings.append(np.round(poly,2).tolist())
        yield dict(region=name,window=window,land=rings)


def compact(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':'))


def generate():
    data=json.loads(ATLAS.read_bytes())
    windows=list(coastlines())
    # Keep the strait's independent islets after the east coast windows.
    old={r['region']:r for r in data['coasts']}
    rows=[old[k] for k in ('penghu','liuqiu','batanes','jiaozhou','east-pearl','jiangsu')]
    rows+=windows+[old['ryukyu']]
    # Leave a funnel at the Qiantang outlet. The modern embankments and
    # reclaimed tidal bars would close its shipping channel at 2-unit resolution.
    rows.append(dict(region='hangzhou-bay',window=[1136,470,1182,490],land=[
        [[1136,470],[1162,470],[1156,474],[1148,478],[1142,482],
         [1148,484],[1168,486],[1182,482],[1182,490],[1136,490]]]))
    data['projection'].update(taiwan=TAIWAN,luzon=LUZON,east=BANDS)
    courses=data['rivers']
    courses['cagayan'][3]=[[1156,963],[1159,953],[1154,947],[1157,939],[1156,933],[1159,927],[1156,923],[1156,917]]
    courses['pampanga'][3]=[[1142,975],[1137,984],[1137,990],[1133,997],[1136,1004],[1131,1012]]
    courses['red_delta'][3]=[[364,888],[375,881],[387,878],[396,880],[411,875],[419,873]]
    def region(r):
        if not r['land']:
            return '    '+compact(r)
        return '    {\n      "region":'+compact(r['region'])+',\n      "window":'+compact(r['window'])+',\n      "land":[\n        '+',\n        '.join(map(compact,r['land']))+'\n      ]\n    }'
    def fields(fields):
        return '{\n    '+',\n    '.join(compact(k)+':'+compact(v) for k,v in fields.items())+'\n  }'
    return ('{\n  "coasts": [\n'+',\n'.join(map(region,rows))+'\n  ],\n  "projection": '+
            fields(data['projection'])+',\n  "rivers":'+fields(data['rivers'])+'\n}\n')


if __name__=='__main__':
    import sys
    text=generate()
    if '--write' in sys.argv:
        ATLAS.write_text(text)
    elif text!=ATLAS.read_text():
        raise SystemExit('Coast configuration differs')

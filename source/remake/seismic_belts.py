"""Disaster 1.1. Schematic source corridors, independent of roads and cities.

These are game parameters, not a hazard map. See docs/disaster-11.md.
Longitude/latitude control physics. Map pixels are only for presentation.
"""
from collections import defaultdict
from functools import lru_cache
import hashlib
from math import atan2, cos, degrees, hypot, log10, pi, radians, sin, sqrt
from typing import NamedTuple

from . import seismic

VERSION = 2
KM = 111.195
STRETCH = sqrt(1.7)  # reciprocal axis factors give a 1.7:1 ellipse of equal area


class Belt(NamedTuple):
    key: str
    tc: str
    ja: str
    rate: int       # chance per 10,000 per game year
    cap: int        # magnitude in tenths
    depth: tuple    # km
    width: int      # half-width in km
    path: tuple     # lon E, lat N in degrees


BELTS = (
    Belt('qilian', '祁連山與河西', '祁連山・河西', 300, 80, (7, 24), 65,
         ((94.6, 39.5), (98.5, 39.2), (101.1, 38.1), (103.1, 37.5))),
    Belt('haiyuan', '海原與隴右', '海原・隴右', 310, 80, (6, 22), 58,
         ((101.5, 37.2), (105.6, 36.5), (106.2, 35.5), (105.5, 34.5))),
    Belt('hehuang', '河湟與甘南', '河湟・甘南', 245, 75, (6, 22), 60,
         ((100.2, 36.8), (102.8, 35.8), (104.8, 33.4))),
    Belt('longmenshan', '龍門山與武都', '龍門山・武都', 360, 80, (6, 25), 45,
         ((102.7, 29.8), (103.6, 31.1), (104.8, 32.3), (105.2, 33.6))),
    Belt('xianshuihe', '鮮水河與安寧河', '鮮水河・安寧河', 340, 78, (5, 20), 42,
         ((100.1, 31.6), (102.1, 29.6), (102.2, 27.9), (103.1, 26.4))),
    Belt('yunnan-west', '滇西與緬北', '雲南西部・ミャンマー北部', 330, 78, (5, 22), 75,
         ((97.3, 27.6), (98.5, 25.0), (99.4, 23.5), (100.0, 21.9))),
    Belt('yunnan-east', '滇東與川南', '雲南東部・四川南部', 240, 75, (5, 20), 54,
         ((102.7, 24.2), (103.0, 26.1), (103.5, 27.1), (104.9, 28.5))),
    Belt('yinshan', '河套與陰山', '河套・陰山', 150, 78, (7, 26), 60,
         ((106.4, 38.0), (106.9, 40.5), (109.8, 40.7), (112.0, 40.8))),
    Belt('fenwei', '汾渭谷地', '汾渭谷地', 230, 80, (6, 24), 40,
         ((105.8, 34.6), (108.9, 34.3), (110.4, 34.7), (111.5, 36.1), (112.6, 37.9), (113.3, 40.0))),
    Belt('heluo', '河洛與豫西', '河洛・河南西部', 95, 71, (7, 22), 42,
         ((110.2, 34.6), (112.5, 34.7), (113.7, 34.7))),
    Belt('taihang', '太行山東麓', '太行山東麓', 160, 75, (7, 25), 52,
         ((113.7, 35.3), (114.6, 37.2), (115.9, 39.5))),
    Belt('bohai', '燕山與渤海', '燕山・渤海', 190, 79, (6, 25), 60,
         ((114.5, 40.8), (116.8, 40.2), (118.2, 39.6), (120.1, 38.3))),
    Belt('tanlu', '郯廬與遼南', '郯廬・遼南', 210, 80, (7, 26), 58,
         ((116.8, 31.2), (118.3, 34.5), (118.8, 36.6), (121.6, 39.7), (123.1, 40.7))),
    Belt('qinba', '秦巴與漢水', '秦巴・漢水', 110, 72, (6, 21), 45,
         ((105.0, 33.0), (107.0, 33.1), (109.0, 32.7), (111.1, 32.6))),
    Belt('yangtze', '長江中下游', '長江中下流', 75, 68, (6, 22), 78,
         ((110.8, 31.0), (114.3, 30.6), (116.1, 29.7), (119.0, 32.1), (121.3, 31.3))),
    Belt('southeast', '閩粵沿海', '福建・広東沿岸', 160, 75, (7, 28), 68,
         ((112.5, 21.9), (116.8, 23.3), (119.4, 25.7), (121.2, 28.0))),
    Belt('qiongzhou', '雷瓊與瓊州海峽', '雷州・瓊州海峡', 90, 75, (6, 22), 44,
         ((109.6, 20.5), (110.5, 20.0), (111.1, 19.8))),
    # Intraplate source areas. Broad swaths, not mapped single faults.
    Belt('korea-west', '朝鮮半島西部', '朝鮮半島西部', 65, 68, (6, 22), 65,
         ((124.9, 39.8), (125.7, 39.0), (125.8, 38.4), (126.8, 37.4))),
    Belt('korea-southeast', '朝鮮半島東南部', '朝鮮半島南東部', 80, 70, (5, 20), 48,
         ((128.9, 35.0), (129.2, 35.8), (129.4, 36.7))),
    Belt('korea-north', '鴨綠江與半島北部', '鴨緑江・半島北部', 45, 66, (7, 24), 65,
         ((124.6, 40.1), (126.2, 41.1), (127.7, 41.6))),
    Belt('taiwan-west', '臺灣西部', '台湾西部', 265, 77, (5, 18), 39,
         ((120.3, 22.7), (120.45, 23.5), (120.7, 24.2), (121.3, 24.9))),
    Belt('taiwan-east', '臺灣東部', '台湾東部', 600, 80, (6, 70), 60,
         ((121.1, 22.2), (121.5, 23.2), (121.7, 24.0), (121.9, 24.7))),
    Belt('taiwan-ne', '臺灣東北與琉球西端', '台湾北東・琉球西端', 320, 77, (6, 28), 42,
         ((121.5, 24.5), (122.2, 24.9), (123.5, 25.2))),
    Belt('manila', '馬尼拉海溝與巴士海峽', 'マニラ海溝・バシー海峡', 350, 80, (10, 68), 60,
         ((119.3, 16.9), (119.5, 18.5), (120.3, 20.2), (120.6, 21.9))),
    Belt('luzon', '呂宋島北部斷裂區', 'ルソン島北部断層域', 365, 78, (5, 25), 67,
         ((121.2, 16.5), (120.9, 17.5), (121.2, 18.4))),
    Belt('luzon-east', '東呂宋海槽', '東ルソントラフ', 200, 77, (9, 55), 46,
         ((123.0, 16.8), (122.7, 18.0), (122.2, 18.8))),
    Belt('dienbien', '越西北萊州與奠邊', 'ベトナム北西部・ディエンビエン', 155, 72, (6, 22), 45,
         ((102.2, 23.1), (103.0, 22.1), (103.0, 21.3), (102.5, 20.3))),
    Belt('redriver', '紅河谷地', '紅河谷地', 125, 71, (6, 23), 38,
         ((100.2, 25.5), (102.6, 23.5), (104.0, 22.5), (105.9, 21.1), (106.6, 20.3))),
    Belt('songma', '越北馬江', 'ベトナム北部・マー川', 105, 70, (6, 22), 44,
         ((103.2, 21.3), (104.5, 20.5), (105.9, 19.8))),
    Belt('songca', '越中北部藍江與沿海', 'ベトナム北中部・カー川沿岸', 55, 66, (6, 22), 44,
         ((104.0, 19.5), (105.7, 18.7), (106.6, 17.7), (106.9, 17.1))),
    Belt('background', '區域背景地震', '地域内の背景地震', 450, 67, (6, 26), 0, ()),
)


class Shock(NamedTuple):
    belt: Belt
    lon: int        # hundredths of a degree
    lat: int
    depth: int
    strike: int     # clockwise from north, modulo 180
    magnitude: int

    def receipt(self, year):
        radius = radii(self.magnitude, self.depth)[0]
        origin = dict(lon=self.lon, lat=self.lat, depth=self.depth, strike=self.strike,
                      major=round(radius*STRETCH*10), minor=round(radius/STRETCH*10))
        return dict(event=f'belt-{year}-{self.belt.key}', belt=[self.belt.tc, self.belt.ja],
                    magnitude=self.magnitude, origin=origin)


@lru_cache(maxsize=256)
def radii(mag, depth):
    """Equivalent radii in km for VI, VII, VIII, IX+. Zero means absent."""
    low, high = (55, 62) if mag <= 62 else (62, 68)
    result = []
    for i in range(4):
        a, b = (seismic.AREAS[m][i] if i < len(seismic.AREAS[m]) else 0 for m in (low, high))
        if a and b:
            area = a*(b/a)**((min(mag, 68)-low)/(high-low))
        elif b:
            onset = 60 if i == 2 else 66
            area = b*max(0, min(mag, 68)-onset+1)/(high-onset+1)
        else:
            area = 0
        if mag > 68:
            area *= 10 ** ((mag-68)/10)
        # Hypocentral-distance proxy, normalized at a 12 km reference depth.
        # A missing band must not be created by a shallow focus.
        result.append(round(sqrt(max(0, area / pi + 12**2 - depth**2)), 3) if area else 0)
    return tuple(result)


@lru_cache(maxsize=len(BELTS))
def _segments(path):
    result = []
    for a, b in zip(path, path[1:]):
        scale = KM*cos(radians((a[1]+b[1])/2))
        dx, dy = (b[0]-a[0])*scale, (b[1]-a[1])*KM
        result.append((a, b, scale, dx, dy, hypot(dx, dy)))
    return tuple(result)


def source(belt, u, v, w):
    if not belt.path:
        return 94.6+31.8*u, 17+25*v, 180*w
    segments = _segments(belt.path)
    offset = u*sum(s[-1] for s in segments)
    for a, b, scale, dx, dy, length in segments:
        if offset <= length:
            break
        offset -= length
    lon, lat = seismic.interpolate(a, b, offset/length)
    shift = (v-w)*belt.width/length
    return lon+dy*shift/scale, lat-dx*shift/KM, degrees(atan2(dx, dy))


def draw(belt, seed, year):
    raw = hashlib.sha256(f'quake/2/{seed}/{year}/{belt.key}'.encode()).digest()
    if int.from_bytes(raw[:8], 'big') % 10000 >= belt.rate:
        return None
    slot, depth, u, v, w, size = (int.from_bytes(raw[i:i+4], 'big') for i in range(8, 32, 4))
    lon, lat, strike = source(belt, u/2**32, v/2**32, w/2**32)
    # Truncated b=1 Gutenberg-Richter distribution, in 0.1 bins.
    tail = 10**(-(belt.cap-54)/10)
    mag = min(belt.cap, 55 + int(-10*log10(1-(1-tail)*size/2**32)))
    low, high = belt.depth
    return slot % 36, Shock(belt, round(100*lon), round(100*lat), low+depth % (high-low+1),
                            round(strike) % 180, mag)


@lru_cache(maxsize=32)
def calendar(seed, year):
    schedule = defaultdict(list)
    for belt in BELTS:
        hit = draw(belt, seed, year)
        if hit:
            slot, shock = hit
            schedule[slot].append(shock)
    return {slot: tuple(hits) for slot, hits in schedule.items()}


def survey(coords, cities, lines, shock):
    limits = radii(shock.magnitude, shock.depth)
    if not limits[0]:
        return [], []
    lon, lat = shock.lon/100, shock.lat/100
    scale = KM*cos(radians(lat))
    s, c = sin(radians(shock.strike)), cos(radians(shock.strike))

    def xy(point):
        east, north = (point[0]-lon)*scale, (point[1]-lat)*KM
        return (east*s+north*c)/STRETCH, (east*c-north*s)*STRETCH

    def classify(distance):
        for i in range(3, -1, -1):
            if limits[i] and distance <= limits[i]:
                return i+6
        return 0

    return seismic.exposure(coords, cities, lines, xy, classify)


@lru_cache(maxsize=1)
def _anchors(catalog):
    return tuple((x, y, *catalog.map_cities[key]['position'])
                 for key, (x, y) in catalog.data['city_coordinates'].items())


@lru_cache(maxsize=32)
def _display_point(points, lon, lat):
    # The drawn map distorts the coast and the far west. Interpolate offsets
    # from nearby immutable city anchors, never snap an offshore source to land.
    scale = KM*cos(radians(lat))
    anchors = []
    for x, y, px, py in points:
        east, north = (lon-x)*scale, (lat-y)*KM
        anchors.append((east**2+north**2, px+east*.4, py-north*.4))
    near = sorted(anchors)[:4]
    weights = [1/max(1, d) for d, _, _ in near]
    return tuple(round(sum(w*a[i] for w, a in zip(weights, near))/sum(weights)) for i in (1, 2))


def markers(catalog, state):
    # The settled slot is still available after 100 newer events evict a
    # receipt. Projection never reruns a city or road exposure calculation.
    result = []
    slot = (state.month-1)*3+(state.day-1)//10
    for shock in calendar(state.seed, state.year).get(slot, ()):
        d = shock.receipt(state.year)
        o = d['origin']
        x, y = _display_point(_anchors(catalog), o['lon']/100, o['lat']/100)
        result.append(dict(event=d['event'], belt=d['belt'], magnitude=d['magnitude'],
                           x=x, y=y, strike=o['strike'], major=o['major'], minor=o['minor']))
    return result

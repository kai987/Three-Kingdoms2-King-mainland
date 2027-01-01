#!/usr/bin/env python3
"""Local-only standalone game server; explicit static/data allowlist.

Start with `python3 -I -S -B game/serve.py`. No dependency installation needed.
The optional audit records actual file opens, imports and HTTP requests.
"""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import re
import signal
import socket
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import BoundedSemaphore, Lock
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'game'
ORIGINAL_EFFECT_CUES = ('5a', '5d', '5e', '60', '61', '62', '65', '68', '69', '88', '8d', '91', '95')
ORIGINAL_UI_IDS = ('facility-armory', 'facility-hospital', 'facility-market', 'facility-school',
                   'command-city', 'command-army', 'command-warehouse', 'command-town',
                   'equipment-weapon-category', 'equipment-armor-category',
                   'event-armory-interior', 'event-market-interior', 'event-sortie',
                   'event-decorative-frame')
EVENT_SCENE_IDS = ('weather-dust', 'weather-typhoon', 'weather-locust', 'weather-cold',
                   'weather-hail', 'weather-snow', 'weather-frost', 'chronicle-sanfu',
                   'chronicle-swarm', 'chronicle-famine', 'chronicle-chibi', 'chronicle-jianan',
                   'chronicle-luoyang',
                   'ai-campaign', 'battle-result', 'battle-started', 'battle-supply-exhausted',
                   'tsunami', 'fire', 'landslide', 'debris-flow', 'liquefaction', 'quake-lake', 'epidemic',
                   'earthquake', 'road-interrupted', 'road-restored',
                   'campaign-defeat', 'campaign-start', 'campaign-victory', 'city-captured',
                   'child-birth', 'city-developed', 'city-founded', 'city-harvest', 'city-renamed', 'city-upgraded', 'civil-unrest',
                   'court-decision', 'officer-unrest',
                   'defection', 'diplomacy-result', 'domestic-report', 'drought', 'duel-result',
                   'duel-started', 'equipment-acquired', 'equipment-bought', 'faction-coup',
                   'faction-coup-skipped', 'faction-ended', 'faction-founded',
                   'faction-founding-skipped', 'flood', 'governor-assigned', 'grain-traded', 'guandu',
                   'historical-dingjun', 'historical-dong-zhuo-coalition',
                   'historical-dong-zhuo-relocation', 'historical-gaopingling', 'historical-goguryeo-expedition',
                   'historical-hanzhong', 'historical-hanzhong-preparation', 'historical-hefei',
                   'historical-hefei-defense', 'historical-liaodong', 'historical-liyang-campaign', 'historical-longyou-response',
                   'historical-memorial', 'historical-nanzhong', 'historical-runan-cai-yang-defeated',
                   'historical-runan-cao-expedition', 'historical-runan-gong-du-joins',
                   'historical-runan-liu-biao-refuge', 'historical-runan-liu-pi-joins',
                   'historical-runan-first-mission', 'historical-runan-cao-ren', 'historical-runan-second-mission',
                   'historical-runan-uprising', 'historical-sun-jian-jingzhou',
                   'historical-sun-liu-alliance', 'historical-sun-liu-alliance-ended',
                   'historical-tongguan', 'historical-wei-invades-shu',
                   'historical-welcome-han-emperor', 'historical-wuhuan-expedition', 'historical-wuzhang', 'historical-xiang-river-boundary', 'historical-xiangfan',
                   'historical-xiapi-expedition', 'historical-yanzhou-counteroffensive',
                   'historical-yiling', 'historical-yizhou-campaign', 'historical-youzhou-pacification',
                   'longzhong-first', 'longzhong-road', 'longzhong-second', 'longzhong-study', 'luzon-construction', 'luzon-survey',
                   'march-arrived', 'march-resupplied', 'march-retreat', 'march-returned',
                   'march-starvation', 'march-weather', 'memorial', 'new-year', 'officer-appeared',
                   'officer-rewarded', 'officer-studied', 'officer-treated', 'prevention-improved',
                   'recruit-failure', 'recruit-success', 'red-cliffs', 'route-discovered',
                   'staff-allegiance', 'staff-candidate', 'staff-declined', 'staff-expired',
                   'staff-hired', 'staff-salary', 'succession', 'tactic', 'town-developed',
                   'transport-arrived', 'transport-departed', 'transport-returned', 'transport-weather',
                   'treasure-found', 'treasure-search-failed', 'treasure-sold', 'wedding', 'wu-southern-mission',
                   # BEGIN work-scenes
                   'works-xuxia',
                   'works-shaopi',
                   'works-tongque',
                   'works-shitou',
                   'works-ruxu',
                   'works-jinhu',
                   'works-bingjing',
                   'works-lingyun',
                   'works-zhuge',
                   'works-jiangzhou',
                   'works-baidi',
                   'works-jiangroute',
                   'works-jiuli',
                   'works-shanhe',
                   'works-jinniu',
                   'works-jianmen',
                   'works-dujiang',
                   'works-qishan',
                   'works-jieting',
                   'works-chian',
                   'works-longyou',
                   'works-chencang',
                   'works-chencangroad',
                   'works-chengguo',
                   'works-hefei',
                   'works-baoxie',
                   'works-ziwu',
                   'works-tangluo',
                   'works-repair',
                   'works-luoyang',
                   'works-huainan',
                   'works-chishan',
                   'works-taichu',
                   'works-hanle',
                   'works-yangan',
                   'works-yinping',
                   'works-zhaoming',
                   'works-lexiang',
                   'works-xiling',
                   'works-lianhu',
                   # END work-scenes
                   # BEGIN history-arc
                   'historical-arc-scarves',
                   'historical-arc-zhuo',
                   'historical-arc-zoujing',
                   'historical-arc-guangyang',
                   'historical-arc-zhoumu',
                   'historical-arc-guangzong',
                   'historical-arc-zhangjue',
                   'historical-arc-hejin',
                   'historical-arc-eunuchs',
                   'historical-arc-capital',
                   'historical-arc-lubu',
                   'historical-arc-changan',
                   'historical-arc-sunce',
                   'historical-arc-sunquan',
                   'historical-arc-xuyou',
                   'historical-arc-wuchao',
                   'historical-arc-huang',
                   'historical-arc-fire',
                   'historical-arc-white',
                   'historical-arc-maicheng',
                   'historical-arc-wei',
                   'historical-arc-xiyu',
                   'historical-arc-han',
                   'historical-arc-wu',
                   'historical-arc-baidi',
                   'historical-arc-jieting',
                   'historical-arc-masu',
                   'historical-arc-wuzhang',
                   'historical-arc-weiyan',
                   'historical-arc-wangling',
                   'historical-arc-guanqiu',
                   'historical-arc-dan',
                   'historical-arc-sima',
                   'historical-arc-yinping',
                   'historical-arc-chengdu',
                   'historical-arc-zhonghui',
                   'historical-arc-jin',
                   'historical-arc-jianye',
                   'historical-arc-himiko',
                   'historical-arc-steppe',
                   'historical-arc-kebineng',
                   'historical-arc-southrevolt',
                   'historical-arc-southescort',
                   'historical-arc-southcourt',
                   'historical-arc-khan',
                   'historical-arc-seal',
                   'historical-arc-fleet',
                   'historical-arc-regent',
                   'historical-arc-floodfan',
                   'historical-arc-chencang',
                   'historical-arc-wuyin',
                   'historical-arc-qishan',
                   'historical-arc-jlongxi',
                   'historical-arc-jtao',
                   'historical-arc-jescort',
                   'historical-arc-jniutou',
                   'historical-arc-jxiping',
                   'historical-arc-jnanan',
                   'historical-arc-jdidao',
                   'historical-arc-jtaoxi',
                   'historical-arc-jduan',
                   'historical-arc-jluo',
                   'historical-arc-jhouhe',
                   'historical-arc-jiahq',
                   'historical-arc-longzhong',
                   'historical-arc-pallava',
                   'historical-arc-ganlu',
                   # END history-arc
                   'historical-wu-funan', 'historical-jiuzhen-revolt', 'historical-xiping-revolt', 'canal-north', 'canal-south', 'canal-grain',
                   'canal-sui', 'canal-pinglu', 'canal-quan', 'canal-xin', 'canal-li', 'canal-jia',
                   'canal-taolu', 'canal-baima', 'canal-lukou', 'canal-huaiyang', 'canal-baichi',)
MAX_BODY_BYTES = 2 * 1024 * 1024
AUDIT_LIMITS = {'file_opens': 5000, 'imports': 1024, 'requests': 4096, 'denied_access': 1024}


def document_entry_path(path):
    """Only the static root and bounded PKCE callback parameters are entry URLs."""
    try:
        url = urlsplit(path)
        if url.path != '/' or url.fragment:
            return False
        if not url.query:
            return True
        args = parse_qs(url.query, keep_blank_values=True, max_num_fields=2)
        return ('code' in args and set(args) <= {'code', 'sb_flow_id'}
                and len(args['code']) == 1 and re.fullmatch(r'[A-Za-z0-9_-]{8,512}', args['code'][0])
                and ('sb_flow_id' not in args or len(args['sb_flow_id']) == 1
                     and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', args['sb_flow_id'][0])))
    except ValueError:
        return False


def versioned_asset_path(path):
    """Resolve one bounded cache key; the static allowlist still gates the path."""
    try:
        url = urlsplit(path)
        if url.scheme or url.netloc or url.fragment or not url.path.startswith('/assets/'):
            return None
        args = parse_qs(url.query, keep_blank_values=True, max_num_fields=1)
        if (set(args) == {'v'} and len(args['v']) == 1
                and re.fullmatch(r'(?:[a-fA-F0-9]{64}|current-map-v[1-9][0-9]{0,3})', args['v'][0])):
            return url.path
    except ValueError:
        pass
    return None


class AuditLog:
    """Optional diagnostics have fixed storage bounds and retain dropped counts."""
    def __init__(self, limits=None):
        self.limits = dict(AUDIT_LIMITS if limits is None else limits)
        self.rows = {key: [] for key in self.limits}
        self.counts = dict.fromkeys(self.limits, 0)
        self.lock = Lock()

    def record(self, kind, value):
        with self.lock:
            self.counts[kind] += 1
            if len(self.rows[kind]) < self.limits[kind]:
                self.rows[kind].append(value)

    def snapshot(self):
        with self.lock:
            return {**{key: list(rows) for key, rows in self.rows.items()},
                    'counts': dict(self.counts), 'limits': dict(self.limits),
                    'truncated': {key: self.counts[key] - len(rows) for key, rows in self.rows.items()}}


def strict_json(raw):
    """Reject ambiguous or excessive JSON before any campaign operation runs."""
    # main() sets the source path; static-asset tools import this file without
    # booting the campaign, so keep the shared parser import lazy.
    from remake.json_boundary import DepthLimitError, loads
    try:
        return loads(raw)
    except DepthLimitError as exc:
        raise ValueError(str(exc)) from None


def accepts_gzip(headers):
    """Require an explicit gzip token; malformed/zero preferences fail closed."""
    qualities = []
    for value in headers.get_all('Accept-Encoding', []):
        for item in value.split(','):
            parts = [part.strip().lower() for part in item.split(';')]
            if parts[0] != 'gzip':
                continue
            if len(parts) == 1:
                qualities.append(1.0)
            elif len(parts) == 2 and re.fullmatch(r'q=(?:0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)', parts[1]):
                qualities.append(float(parts[1][2:]))
            else:
                qualities.append(0.0)
    return bool(qualities) and min(qualities) > 0


def audio_effect_static_assets():
    """Only explicitly shipped short original cues are public, not a directory."""
    return {f'/assets/audio/original/effects/seq-{cue}.wav':
            (f'assets/audio/original/effects/seq-{cue}.wav', 'audio/wav')
            for cue in ORIGINAL_EFFECT_CUES}


def original_ui_static_assets():
    """Publish the small reviewed UI set, never source windows or emulator states."""
    result = {'/assets/original-ui/index.json':
              ('assets/original-ui/index.json', 'application/json; charset=utf-8')}
    for identity in ORIGINAL_UI_IDS:
        for name in (f'{identity}-4x.png', f'pixel-base/{identity}.png', f'source/{identity}.png'):
            path = 'assets/original-ui/' + name
            result['/' + path] = (path, 'image/png')
    return result


def equipment_icon_static_assets():
    """Only the fixed per-item remake icons are public; generation sources stay local."""
    result = {'/assets/equipment-icons/index.json':
              ('assets/equipment-icons/index.json', 'application/json; charset=utf-8')}
    for slot, count in (('weapon', 29), ('armor', 8)):
        for identity in range(count):
            path = f'assets/equipment-icons/{slot}-{identity}.png'
            result['/' + path] = (path, 'image/png')
    return result


def playable_catalogs():
    # Append independent openings without changing the frozen campaign index.
    return [name for group in ('campaigns', 'supplements')
            for name in json.loads((HERE / 'data' / group / 'index.json').read_text(encoding='utf-8'))['catalogs']]


def regional_art_static_assets():
    """Publish only the named paintings and regional symbols used by this build."""
    assets = {'/' + name: (name, 'text/javascript; charset=utf-8')
              for name in ('officer-paintings.js', 'regional-art.js')}
    registry = (HERE / 'officer-paintings.js').read_text(encoding='utf-8')
    portraits = json.loads(registry.split('Object.freeze(', 1)[1].split(');', 1)[0])
    names = []
    for key, side in portraits.items():
        if not re.fullmatch(r'[a-z0-9_-]{1,100}', key) or not isinstance(side, int) or side < 160:
            raise ValueError('Invalid officer painting')
        names.append(f'officers/{key}')
    busts = json.loads(registry.split('globalThis.ClerkBusts=Object.freeze(', 1)[1].split(');', 1)[0])
    for key in busts:
        if not re.fullmatch(r'(?:local-[a-z_]{2,24}-[0-9]{1,2}|kin-[0-9]{2,3}|clerk-[0-9]{2})', key):
            raise ValueError('Invalid clerk bust')
        folder = 'court/people' if key.startswith('clerk-') else 'frontier'
        names.append(f'{folder}/bust/{key}')
    dress = json.loads(registry.split('globalThis.CourtCostumes=Object.freeze(', 1)[1].split(');', 1)[0])
    for key, variants in dress.items():
        if not re.fullmatch(r'(?:san14-candidate-[0-9]{4}|historical-han-[a-z]+)', key):
            raise ValueError('Invalid ceremonial portrait')
        for kind in ('daily', 'ceremony'):
            if kind in variants:
                names.append(f'court/rulers/{kind}/{key}')
            if 'later' + kind.title() in variants:
                names.append(f'court/rulers/{kind}/later/{key}')
    # Only ship dated variants listed alongside the officer framing data.
    later = json.loads(registry.split('globalThis.PortraitLater=Object.freeze(', 1)[1].split(');', 1)[0])
    for identity, frame in later.items():
        if not re.fullmatch(r'[a-z0-9_-]{1,100}(?:@royal)?', identity) or len(frame) != 6:
            raise ValueError('Invalid dated painting')
        key, _, royal = identity.partition('@')
        folder = 'officers' if key in portraits else 'court/rulers'
        if royal:
            folder += '/imperial'
        names.append(f'{folder}/later/{key}')
    for culture in ('xiongnu', 'arsacid', 'sasan', 'kangju', 'sogd', 'dayuan', 'khwarazm'):
        names.extend(f'regional/town-{culture}-{tier}' for tier in ('outpost','normal','large','giant'))
        names.extend(f'regional/port-{culture}-{kind}' for kind in ('river','sea'))
    for kind, keys in (
            ('town', 'bactria gandhara taxila mathura ganges oasis southern lanka steppe highland taiga '
                     'yayoi fortress samhan pyu mekong cham islands upland woodland'),
            ('port', 'yayoi samhan india lanka pyu mekong islands')):
        names.extend(f'regional/{kind}-{k}' for k in keys.split())
    names.extend('oil/' + key for key in (
        'normal large giant outpost gate mine forge granary quay-sea quay-river quay-ferry watch '
        'infantry cavalry wagon caravan merchant-river guard-river merchant-sea guard-sea tent salt weaving shipyard relief '
        'stable timber tea spice cart bow shield catapult well fire hall depot lambert'
    ).split())
    for key in names:
        path = f'assets/{key}.webp'
        if (HERE / path).is_file() and not (HERE / path).is_symlink():
            assets['/' + path] = (path, 'image/webp')
    return assets


def court_ruler_static_assets():
    """Publish only the named portraits from the generated client registry."""
    assets = {'/court-rulers.js': ('court-rulers.js', 'text/javascript; charset=utf-8')}
    registry = (HERE / 'court-rulers.js').read_text(encoding='utf-8')
    for key in re.findall(r'^  "((?:san14-candidate-[0-9]{4}|historical-[a-z-]+|world-[a-z_]+-chief))":', registry, re.M):
        tiers = ('',)
        if key in ('san14-candidate-0521', 'san14-candidate-0952',
                   'san14-candidate-0553', 'san14-candidate-0032'):
            tiers += ('imperial/',)
        for tier in tiers:
            path = f'assets/court/rulers/{tier}{key}.webp'
            if (HERE / path).is_file() and not (HERE / path).is_symlink():
                assets['/' + path] = (path, 'image/webp')
    return assets


def historical_cover_static_assets():
    """Publish the catalog paintings and the curated historical scenes."""
    assets = {}
    keys = ['zhang-jiao', 'changshe', 'guangzong', 'baima', 'longzhong', 'changban', 'xiaoyao', 'white-robes', 'yiling', 'eight-formations', 'wooden-ox', 'ganlu']
    # Keep both web entry points on the same explicit list as the carousel.
    registry = (HERE / 'loading-cover.js').read_text(encoding='utf-8')
    keys.extend(re.findall(r'^  \["mainland[0-9]{3}-[0-9]{2}(?:-[a-z]+)?","(record-[0-9]{3})",', registry, re.M))
    keys.extend(Path(name).stem for name in playable_catalogs()
                if re.fullmatch(r'(?:campaigns|supplements)/[0-9]{3}-[0-9]{2}(?:-[a-z]+)?\.json', name))
    for key in keys:
        if key[0].isdigit():
            thumb = f'assets/loading/chapters/{key}.webp'
            assets['/' + thumb] = (thumb, 'image/webp')
        for size in ('', '4k/'):
            path = f'assets/loading/history/{size}{key}.webp'
            if (HERE / path).is_file() and not (HERE / path).is_symlink():
                assets['/' + path] = (path, 'image/webp')
    return assets


def event_scene_static_assets():
    """Publish the reviewed event backdrops without exposing other artwork."""
    return {f'/assets/event-scenes/{scene}.webp':
            (f'assets/event-scenes/{scene}.webp', 'image/webp')
            for scene in EVENT_SCENE_IDS}


def _listed_assets(here, directory, schema, filenames, *, limit=None, index_fallback=False, scale=None):
    """Resolve reviewed manifest filenames; preserve each family's admission and size policy."""
    here = Path(here) if here is not None else HERE
    base = here / 'assets' / directory
    index = base / 'index.json'
    if (here / 'assets').is_symlink() or base.is_symlink() or index.is_symlink():
        return {}
    prefix = '/assets/' + directory + '/'
    result = {prefix + 'index.json': (prefix[1:] + 'index.json', 'application/json; charset=utf-8')}
    pattern = re.compile(re.escape(prefix) + filenames)

    def visit(value):
        if isinstance(value, dict):
            path = value.get('path')
            if isinstance(path, str) and pattern.fullmatch(path) and (limit is None or len(result) < limit):
                target = here / path[1:]
                if not target.is_symlink() and target.is_file():
                    mime = 'image/png' if path.endswith('.png') else 'application/json; charset=utf-8'
                    result[path] = (path[1:], mime)
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    try:
        data = json.loads(index.read_text(encoding='utf-8'))
        if isinstance(data, dict) and data.get('schema') == schema and (scale is None or data.get('scale') == scale):
            visit(data)
            return result
    except (OSError, ValueError):
        pass
    return result if index_fallback else {}


def battle_static_assets(here=None):
    return _listed_assets(here, 'battle-original', 'tk2-battle-original-v1',
                          r'[A-Za-z0-9_-]+\.png', index_fallback=True)


def battlefield_static_assets(here=None):
    """Only the thirty exported map PNGs and their metadata are public."""
    here = Path(here) if here is not None else HERE
    base = here / 'assets/battlefields'
    if (here / 'assets').is_symlink() or base.is_symlink() or (base / 'index.json').is_symlink():
        return {}
    result = {'/assets/battlefields/index.json': ('assets/battlefields/index.json', 'application/json; charset=utf-8')}
    try:
        data = json.loads((base / 'index.json').read_text(encoding='utf-8'))
        if data.get('schema') != 'tk2-original-battlefields-v1' or not isinstance(data.get('maps'), dict):
            return result
        for index in range(30):
            identity = f'original-{index:02d}'
            row = data['maps'].get(identity, {})
            path = f'/assets/battlefields/{identity}.png'
            target = here / path.lstrip('/')
            if row.get('id') == identity and row.get('path') == path and not target.is_symlink() and target.is_file():
                result[path] = (path.lstrip('/'), 'image/png')
    except (OSError, ValueError, AttributeError):
        pass
    return result


def siege_static_assets(here=None):
    return _listed_assets(here, 'siege-original', 'tk2-original-siege-assets-v1',
                          r'[a-z0-9_-]+\.(?:png|json)', limit=128)


def battle_marker_static_assets(here=None):
    return _listed_assets(here, 'battle-markers-original', 'tk2-battle-markers-original-v1',
                          r'[a-z0-9_-]+\.(?:png|json)', limit=16)


def soldier_combat_static_assets(here=None):
    """Ship only the ten reviewed four-frame attack atlases and their proof."""
    here = Path(here) if here is not None else HERE
    prefix = '/assets/soldier-combat-actions-v1/'
    base = here / prefix.lstrip('/')
    index = base / 'index.json'
    if here.is_symlink() or (here / 'assets').is_symlink() or base.is_symlink() or index.is_symlink():
        return {}
    try:
        if index.stat().st_size > 256 * 1024:
            return {}
        data = json.loads(index.read_text(encoding='utf-8'))
        actions = {'infantry': ('melee',), 'archer': ('melee', 'ranged'),
                   'cavalry': ('melee',), 'general': ('melee',)}
        phases = {'melee': ('ready', 'windup', 'strike', 'recover'),
                  'ranged': ('nock', 'draw', 'release', 'recover')}
        if (not isinstance(data, dict) or data.get('schema') != 'tk2-soldier-combat-actions-v1'
                or data.get('scale') != 4 or data.get('logical_size') != [16, 16]
                or data.get('frame_size') != [64, 64] or data.get('frames_per_action') != 4
                or data.get('originals_retained') is not True
                or not isinstance(data.get('types'), dict) or set(data['types']) != set(actions)):
            return {}
        result = {prefix + 'index.json': (prefix.lstrip('/') + 'index.json', 'application/json; charset=utf-8')}
        def checked_file(name, expected_hash, maximum):
            if not isinstance(expected_hash, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_hash):
                raise ValueError('Invalid combat-art digest')
            target = base / name
            if target.is_symlink() or not target.is_file() or target.stat().st_size > maximum:
                raise ValueError('Invalid combat-art file')
            raw = target.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected_hash:
                raise ValueError('Combat-art file differs from its manifest')
            return raw
        for kind, allowed in actions.items():
            if not isinstance(data['types'][kind], dict) or set(data['types'][kind]) != set(allowed):
                return {}
            for action in allowed:
                variants = data['types'][kind][action]
                if not isinstance(variants, dict) or set(variants) != {'friendly', 'enemy'}:
                    return {}
                for side in ('friendly', 'enemy'):
                    name = f'{kind}-{action}-{side}.png'
                    row = variants[side]
                    expected_frames = [dict(phase=phase, source_rect=[n * 64, 0, 64, 64])
                                       for n, phase in enumerate(phases[action])]
                    if (not isinstance(row, dict) or row.get('path') != prefix + name
                            or row.get('width') != 256 or row.get('height') != 64
                            or row.get('facing') != 'right' or row.get('anchor') != {'x': 8, 'y': 16}
                            or row.get('frames') != expected_frames):
                        return {}
                    raw = checked_file(name, row.get('sha256'), 1024 * 1024)
                    if (raw[:8] != b'\x89PNG\r\n\x1a\n' or len(raw) < 24
                            or int.from_bytes(raw[16:20], 'big') != 256
                            or int.from_bytes(raw[20:24], 'big') != 64):
                        return {}
                    result[prefix + name] = (prefix.lstrip('/') + name, 'image/png')
        proof = data.get('provenance')
        if not isinstance(proof, dict) or proof.get('path') != prefix + 'provenance.json':
            return {}
        proof_data = json.loads(checked_file('provenance.json', proof.get('sha256'), 512 * 1024))
        if (proof_data.get('schema') != 'tk2-soldier-combat-actions-provenance-v1'
                or proof_data.get('originals_retained') is not True):
            return {}
        result[prefix + 'provenance.json'] = (prefix.lstrip('/') + 'provenance.json', 'application/json; charset=utf-8')
        return result
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def map_canal_static_assets():
    # Serve only compiled works, never the source survey or build receipts.
    keys = 'xin li jia taolu baima lukou bian huaiyang baichi pogang'.split()
    files = [f'assets/map-canals/{key}-{projection}.webp'
             for key in keys for projection in ('eqc', 'laea')]
    files.extend(f'assets/map-waterworks/{key}-{season}.webp'
                 for key in keys for season in ('spring', 'summer', 'autumn', 'winter'))
    return {'/' + name: (name, 'image/webp') for name in files}


def map_detail_static_assets():
    from itertools import chain
    charts = ('world', 'expanded', 'outpost', 'normal', 'large', 'giant', *(f'eqc-{x}-{y}' for x in range(-2, 12) for y in range(-2, 12)))
    files = (f'assets/map-detail/{projection}-{x}-{y}.webp'
             for projection, count in [('eqc', 6), ('laea', 4)]
             for x in range(count) for y in range(count))
    # Keep fall at its original URLs. Only background art has seasonal editions.
    seasonal = ('world', 'expanded', *(key for key in charts if key.startswith('eqc-')))
    files = chain(files, (f'assets/map-426/{key}.webp' for key in charts),
                  (f'assets/map-426/{season}/{key}.webp'
                   for season in ('spring', 'summer', 'winter') for key in seasonal),
                  (f'assets/map-426/{level}/{season}{key}.webp'
                   for level in ('d4', 'd6', 'mid', 'd12')
                   for season in ('', 'spring/', 'summer/', 'winter/')
                   for key in seasonal if key.startswith('eqc-')),
                  (f'assets/map-426/{level}/{season}{key}.webp'
                   for level in ('atlas1', 'atlas2', 'atlas4')
                   for season in ('', 'spring/', 'summer/', 'winter/')
                   for key in ('world', 'expanded')))
    return {'/' + name: (name, 'image/webp') for name in files}


def enhanced_battle_static_assets(here=None):
    return _listed_assets(here, 'battle-enhanced', 'tk2-battle-enhanced-v1',
                          r'[A-Za-z0-9_-]+\.png', index_fallback=True, scale=4)


class GameHTTPServer(ThreadingHTTPServer):
    # Browsers open the deferred scripts/fonts/images concurrently. Python's
    # default backlog5 can reset those sockets while a catalog response is busy.
    request_queue_size = 128
    daemon_threads = False

    def __init__(self, address, handler, *, max_workers=32, request_timeout=5):
        self.workers = BoundedSemaphore(max_workers)
        self.request_timeout = request_timeout
        self.connections = set()
        self.connections_lock = Lock()
        super().__init__(address, handler)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(self.request_timeout)
        return connection, address

    def process_request(self, request, client_address):
        if not self.workers.acquire(blocking=False):
            # Admission never waits for a worker or a slow peer to read a reply.
            try:
                request.setblocking(False)
                request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nConnection: close\r\n'
                                b'Content-Length: 0\r\nCache-Control: no-store\r\nRetry-After: 1\r\n\r\n')
            except OSError:
                pass
            self.shutdown_request(request)
            return
        with self.connections_lock:
            self.connections.add(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            with self.connections_lock:
                self.connections.discard(request)
            self.workers.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.connections_lock:
                self.connections.discard(request)
            self.workers.release()

    def server_close(self):
        # Wake idle header/body readers before ThreadingMixIn joins its workers.
        with self.connections_lock:
            connections = list(self.connections)
        for connection in connections:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        super().server_close()


def painted_portrait_static_assets():
    """Identical allowlist for local play and the published campaign."""
    static = {'/portraits.js': ('portraits.js', 'text/javascript; charset=utf-8'),
              '/portraits.css': ('portraits.css', 'text/css; charset=utf-8'),
              '/assets/court/attributes.webp': ('assets/court/attributes.webp', 'image/webp')}
    keys = [f'clerk-{n:02}' for n in range(1, 11)]
    keys.extend('clerk messenger merchant doctor teacher recruit soldier steward attendant ruler'.split())
    for key in keys:
        path = f'assets/court/people/{key}.webp'
        static['/' + path] = (path, 'image/webp')
    return static


# Only used by the offline provenance checks for the archived pixel artwork.
def portrait_static_assets(here=HERE):
    """Register exact presentation URLs, never a browsable asset directory.

    The deployed index fixes the portrait allowlist for this server process. A missing
    or malformed index leaves the frontend's explicit missing-portrait fallback.
    Neither build evidence nor original ROM inputs are exposed.
    """
    static = {'/portraits.js': ('portraits.js', 'text/javascript; charset=utf-8'),
              '/portraits.css': ('portraits.css', 'text/css; charset=utf-8'),
              '/assets/portraits/index.json': ('assets/portraits/index.json', 'application/json; charset=utf-8')}
    root = Path(here).resolve()
    base = root / 'assets/portraits'
    index = base / 'index.json'
    if (root / 'assets').is_symlink() or base.is_symlink() or index.is_symlink():
        return static
    try:
        data = json.loads(index.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return static
    people = data.get('people') if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get('schema') != 'tk2-portraits-v1' or not isinstance(people, dict):
        return static
    # The Guandu catalog introduces Cai Yang at runtime using the reviewed
    # name on original archive entry 83.
    cai = base / 'original/083.png'
    if not cai.parent.is_symlink() and not cai.is_symlink() and cai.is_file():
        static['/assets/portraits/original/083.png'] = ('assets/portraits/original/083.png', 'image/png')
    for person_id, row in people.items():
        path = row.get('path') if isinstance(row, dict) else None
        if not isinstance(path, str) or not re.fullmatch(r'/assets/portraits/(original|generated)/[A-Za-z0-9_-]+\.png', path):
            continue
        target = root / path.lstrip('/')
        if target.parent.is_symlink() or target.is_symlink():
            continue
        static[path] = (path.lstrip('/'), 'image/png')
        if re.fullmatch(r'[A-Za-z0-9_-]+', person_id) is None:
            continue
        for kind, width, height in (('enhanced', 128, 160), ('refined', 512, 640), ('white', 512, 640)):
            variant = row.get(kind)
            expected = f'/assets/portraits/{kind}/{person_id}.png'
            if (not isinstance(variant, dict) or variant.get('width') != width
                    or variant.get('height') != height or variant.get('path') != expected):
                if kind == 'enhanced':
                    break
                continue
            target = root / expected.lstrip('/')
            if target.parent.is_symlink() or target.is_symlink():
                if kind == 'enhanced':
                    break
                continue
            static[expected] = (expected.lstrip('/'), 'image/png')
            if kind == 'white' and re.fullmatch(r'[a-z0-9-]{1,128}', person_id):
                thumbnail = f'assets/portraits/thumb/{person_id}.webp'
                small = root / thumbnail
                if not small.parent.is_symlink() and not small.is_symlink() and small.is_file():
                    static['/' + thumbnail] = (thumbnail, 'image/webp')
    return static


def frontier_portrait_static_assets(here=HERE):
    root = Path(here).resolve()
    folder = root / 'assets/frontier'
    if folder.is_symlink() or folder.parent.is_symlink() or not folder.is_dir():
        return {}
    result = {}
    for target in sorted(folder.glob('*.webp')):
        if (target.is_symlink() or not target.is_file() or not re.fullmatch(
                r'(?:kin-(?:0[1-9]|[1-9][0-9]|[12][0-9]{2}|3[0-5][0-9]|360)|local-[a-z_]{2,24}-(?:[1-9]|1[0-7])|world-zhouhu-(?:chief|guard))\.webp', target.name)):
            continue
        path = target.relative_to(root).as_posix()
        result['/'+path] = (path, 'image/webp')
    return result


def civil_portrait_static_assets(here=HERE):
    """Allow only the fixed civil portrait keys used by current and legacy saves."""
    root = Path(here).resolve()
    base = root / 'assets/civil-staff'
    enhanced = base / 'enhanced'
    index = enhanced / 'index.json'
    if (root / 'assets').is_symlink() or base.is_symlink():
        return {}
    static = {}
    if not (base / 'white').is_symlink():
        for number in range(1, 11):
            relative = f'assets/civil-staff/white/clerk-{number:02d}.png'
            target = root / relative
            if not target.is_symlink() and target.is_file():
                static['/' + relative] = (relative, 'image/png')
    if enhanced.is_symlink() or index.is_symlink():
        return static
    static['/assets/civil-staff/enhanced/index.json'] = (
        'assets/civil-staff/enhanced/index.json', 'application/json; charset=utf-8')
    try:
        data = json.loads(index.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return static
    if (not isinstance(data, dict) or data.get('schema') != 'tk2-civil-portraits-v1' or
            data.get('width') != 128 or data.get('height') != 160 or not isinstance(data.get('portraits'), dict)):
        return static
    for key in ('clerk-1', 'clerk-2', 'clerk-3'):
        row = data['portraits'].get(key)
        path = f'/assets/civil-staff/enhanced/{key}.png'
        if (not isinstance(row, dict) or row.get('path') != path or
                row.get('width') != 128 or row.get('height') != 160):
            continue
        target = root / path.lstrip('/')
        if not target.is_symlink() and target.is_file():
            static[path] = (path.lstrip('/'), 'image/png')
    return static


def static_file_bytes(here, name):
    """Keep even a replaced symlink inside the explicitly served game tree."""
    root = Path(here).resolve()
    target = root / name
    try:
        target.resolve().relative_to(root)
    except ValueError:
        raise FileNotFoundError(name) from None
    for directory in ('assets/court/people', 'assets/portraits', 'assets/battle-original', 'assets/battle-enhanced', 'assets/civil-staff', 'assets/original-ui', 'assets/equipment-icons'):
        if name.startswith(directory + '/') and (target.is_symlink() or target.parent.is_symlink() or
                                                  (root / directory).is_symlink() or
                                                  (root / 'assets').is_symlink()):
            raise FileNotFoundError(name)
    return target.read_bytes()


class TestBench:
    """One explicitly opted-in, loopback-only game. No test parameters in saves."""
    limits = {'grain':(0, 500), 'gold':(0, 500), 'outbreak':(0, 500), 'speed':(50, 300)}

    def __init__(self, session):
        self.session = session
        self.rates = dict.fromkeys(self.limits, 100)
        self.original = {key:c.sha256 for key,c in session.catalogs.items()}
        for catalog in session.catalogs.values():
            catalog.test_rates = self.rates
            self._speed(catalog, 100)
        # A running game can already hold a derived world or GIS catalog.
        # Rebuild it from the lab's new base identity before taking a snapshot.
        active = session.game.catalog
        base = session.catalogs[active.data['id']]
        if active is not base:
            if active.data.get('full_world'):
                base = session.world_catalog(base)
            if active.data.get('travel_rules', {}).get('geometry_sha256') == active.sha256:
                base = session.surveyed_catalog(base)
            session.game.catalog = base

    def _speed(self, catalog, speed):
        # A saved itinerary must replay at its original speed. Lab files are
        # intentionally incompatible with production and other movement presets.
        key = catalog.data['id']
        catalog.data['_test_speed'] = speed
        catalog.sha256 = hashlib.sha256(f'lab:{self.original[key]}:{speed}'.encode()).hexdigest()

    def snapshot(self):
        s = self.session
        with s.lock:
            return dict(rates=self.rates.copy(), revision=s.revision,
                        active_speed=s.game.catalog.data['_test_speed'], active=s.game.state is not None)

    def apply(self, data):
        from remake.errors import GameError
        s = self.session
        with s.lock:
            rates = data.get('rates')
            if (data.keys() != {'rates','revision'} or type(data['revision']) is not int
                    or type(rates) is not dict or rates.keys() != self.limits.keys()
                    or any(type(rates[k]) is not int or not lo <= rates[k] <= hi
                           for k,(lo,hi) in self.limits.items())):
                raise GameError('測試參數超出範圍。')
            if data['revision'] != s.revision:
                raise GameError('進度已變更，請重新開啟測試參數。',409)
            if rates != self.rates:
                self.rates.update(rates)
                if s.game.state is None:
                    self._speed(s.game.catalog, rates['speed'])
                s._opening_incomes.clear()
                s._opening_previews = None
                s.game.revision += 1
            return self.snapshot()

    def start(self, payload, execute):
        s = self.session
        with s.lock:
            key = payload.get('scenario',s.game.catalog.data['id']) if isinstance(payload,dict) else None
            catalog = s.catalogs.get(key) if isinstance(key,str) else None
            if catalog is None:
                return execute()
            old = catalog.data['_test_speed']
            self._speed(catalog, self.rates['speed'])
            try:
                return execute()
            except Exception:
                self._speed(catalog, old)
                raise


def make_handler(game, cloud_config, cloud_csp, static, audit=None, here=HERE, *, lab=None):
    from remake.errors import GameError, INVALID_SAVE_MESSAGE
    from remake.view_transport import VIEW_CACHE_REQUEST, ViewTransport, encoding_response

    transport = ViewTransport()

    def campaign_view(path, payload, tokens):
        def execute():
            if lab and (path == '/api/load' or payload.get('kind') == 'new'):
                return lab.start(payload.get('save' if path == '/api/load' else 'payload'), submit)
            return submit()

        def submit():
            if path == '/api/load':
                return game.load_save(payload.get('save'), payload.get('revision'))
            return game.command(payload.get('kind'), payload.get('payload', {}), payload.get('revision'))

        if tokens is None:
            return execute()
        # Encoding may reference the live ledger. Freeze the bytes under the
        # session lock, then compress and write to the socket after releasing it.
        with game.lock, encoding_response():
            view = execute()
            if view['game'] and view['game']['player'] == 'observer':
                view = transport.pack(view, game.game.catalog.sha256, tokens['view'],
                                      known_scenarios=tokens['scenarios'], shared_rows=True,
                                      scenario_previews=game._opening_previews)
            return json.dumps(view, ensure_ascii=False, allow_nan=False).encode()

    class Handler(BaseHTTPRequestHandler):
        # Every response closes its connection, including rejections with unread bodies.
        protocol_version = 'HTTP/1.0'

        def log_message(self, *unused):
            pass

        def handle(self):
            try:
                super().handle()
            except (ConnectionError, TimeoutError):
                self.close_connection = True

        def parse_request(self):
            if not super().parse_request():
                return False
            port = self.server.server_address[1]
            authorities = {f'127.0.0.1:{port}', f'localhost:{port}'}
            if port == 80:
                authorities.update(('127.0.0.1', 'localhost'))
            hosts = self.headers.get_all('Host', [])
            origins = self.headers.get_all('Origin', [])
            sites = self.headers.get_all('Sec-Fetch-Site', [])
            # Email confirmations and ordinary links may navigate to the static
            # shell from another site. This exception never covers API data,
            # subresources, frames, writes, or invalid Host/Origin headers.
            document_entry = (self.command == 'GET' and document_entry_path(self.path)
                              and self.headers.get_all('Sec-Fetch-Mode', []) == ['navigate']
                              and self.headers.get_all('Sec-Fetch-Dest', []) == ['document'])
            site_allowed = (not sites or len(sites) == 1 and
                            (sites[0] in ('same-origin', 'none') or
                             document_entry and sites[0] in ('same-site', 'cross-site')))
            target = self.requestline.split()[1]
            if (len(hosts) != 1 or hosts[0] not in authorities
                    or origins and (len(origins) != 1 or origins[0] not in {'http://' + host for host in authorities})
                    or not site_allowed
                    or not target.startswith('/') or target.startswith('//')):
                self.send(403, {'error': '请在本地游戏页面操作。'})
                return False
            return True

        def send(self, status, data, mime='application/json; charset=utf-8', *, etag=None):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
            vary = status == 200 and self.path.startswith('/api/') and self.path != '/api/save' and mime.startswith('application/json')
            compressed = False
            if vary and len(data) >= 4096 and accepts_gzip(self.headers):
                packed = gzip.compress(data, compresslevel=1, mtime=0)
                if len(packed) < len(data):
                    data, compressed = packed, True
            self.close_connection = True
            self.connection.settimeout(self.server.request_timeout)
            self.send_response(status)
            self.send_header('Content-Type', mime)
            if status not in (204, 304):
                self.send_header('Content-Length', str(len(data)))
            self.send_header('Connection', 'close')
            self.send_header('Cache-Control', 'private, no-cache' if etag else 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', cloud_csp)
            if etag:
                self.send_header('ETag', etag)
            if vary:
                self.send_header('Vary', 'Accept-Encoding')
            if compressed:
                self.send_header('Content-Encoding', 'gzip')
            complete = False
            try:
                self.end_headers()
                self.wfile.write(data)
                self.wfile.flush()
                complete = True
            finally:
                if audit is not None:
                    safe_path = (self.path.split('?', 1)[0][:2048] + '?[query omitted]'
                                 if '?' in self.path else self.path[:2048])
                    audit.record('requests', {'method': self.command[:32], 'path': safe_path,
                                             'status': status, 'bytes': len(data) if complete else 0,
                                             'complete': complete})

        def do_GET(self):
            try:
                if lab and self.path == '/api/test-rates':
                    return self.send(200, lab.snapshot())
                if self.path == '/api/state':
                    return self.send(200, game.view())
                if self.path == '/api/cloud-config':
                    return self.send(200, cloud_config)
                if self.path == '/api/march-status':
                    from remake.march_core import backend_status
                    return self.send(200, backend_status())
                if urlsplit(self.path).path in ('/api/march-preview', '/api/map-military', '/api/lineage', '/api/industry'):
                    try:
                        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True,
                                         strict_parsing=True, max_num_fields=5 if urlsplit(self.path).path=='/api/industry' else 4,
                                         encoding='utf-8', errors='strict')
                    except (ValueError, UnicodeError):
                        raise GameError('查询参数无效。') from None
                    if urlsplit(self.path).path == '/api/industry':
                        if set(query)!={'revision','city','good','count','direction'} or any(len(v)!=1 for v in query.values()):
                            raise GameError('查詢參數無效。')
                        return self.send(200,game.industry_quote(**{k:v[0] for k,v in query.items()}))
                    if urlsplit(self.path).path in ('/api/map-military','/api/lineage'):
                        if set(query) != {'revision'} or len(query['revision']) != 1:
                            raise GameError('查询参数无效。')
                        read = game.lineage if urlsplit(self.path).path == '/api/lineage' else game.military_map
                        return self.send(200, read(query['revision'][0]))
                    if set(query) != {'source', 'target', 'revision'} or any(len(v) != 1 for v in query.values()):
                        raise GameError('查询参数无效。')
                    return self.send(200, game.preview_march(**{key: value[0] for key, value in query.items()}))
                if urlsplit(self.path).path == '/api/march-config':
                    try:
                        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True, max_num_fields=1)
                    except ValueError:
                        raise GameError('行军查询参数无效。')
                    if set(query) != {'scenario'} or len(query['scenario']) != 1:
                        raise GameError('行军查询参数无效。')
                    catalog = game.march_catalog(query['scenario'][0])
                    if catalog is None:
                        raise GameError('未找到这个剧本。')
                    from remake.march_core import config_for
                    return self.send(200, config_for(catalog.data))
                if self.path == '/api/save?compact=1':
                    return self.send(200, game.export_save(compact=True))
                if self.path == '/api/save':
                    return self.send(200, game.export_save())
                if urlsplit(self.path).path == '/api/city-preview':
                    try:
                        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True, max_num_fields=2)
                    except ValueError:
                        raise GameError('城池查询参数无效。')
                    if set(query) != {'scenario', 'city'} or any(len(v) != 1 for v in query.values()):
                        raise GameError('城池查询参数无效。')
                    return self.send(200, game.preview_city(query['scenario'][0], query['city'][0]))
                static_path = '/' if document_entry_path(self.path) else (versioned_asset_path(self.path) or self.path)
                if static_path in static:
                    name, mime = static[static_path]
                    try:
                        data = static_file_bytes(here, name)
                        if lab and name == 'index.html':
                            data = data.replace(b'</head>', b'<link rel="stylesheet" href="/test-lab.css">'
                                               b'<script src="/test-lab.js" defer></script></head>')
                    except OSError:
                        return self.send(404, {'error': '未找到这个资源。'})
                    etag = '"' + hashlib.sha256(data).hexdigest() + '"'
                    tags = ','.join(self.headers.get_all('If-None-Match', [])).split(',')
                    if any(tag.strip() == '*' or tag.strip().removeprefix('W/') == etag for tag in tags):
                        return self.send(304, b'', mime, etag=etag)
                    return self.send(200, data, mime, etag=etag)
                self.send(404, {'error': '未找到这个页面。'})
            except GameError as exc:
                self.send(exc.status, {'error': str(exc)})
            except (ConnectionError, TimeoutError):
                pass

        def do_POST(self):
            try:
                tuning = lab is not None and self.path == '/api/test-rates'
                if not tuning and self.path not in ('/api/command', '/api/load', '/api/transfer-preview', '/api/logistics-preview', '/api/regional-market-preview', '/api/strategic-granary-preview', '/api/infrastructure-preview'):
                    return self.send(404, {'error': '未找到这个操作。'})
                lengths = self.headers.get_all('Content-Length', [])
                if (self.headers.get_all('Transfer-Encoding') or len(lengths) != 1
                        or re.fullmatch(r'[0-9]+', lengths[0]) is None):
                    return self.send(400, {'error': '操作数据长度无效。'})
                digits = lengths[0].lstrip('0') or '0'
                if len(digits) > 7 or int(digits) > MAX_BODY_BYTES:
                    return self.send(413, {'error': '存档或操作数据大小无效。'})
                length = int(digits)
                if not length or len(self.headers.get_all('Content-Type', [])) != 1 or self.headers.get_content_type() != 'application/json' or self.headers.get_all('Content-Encoding'):
                    return self.send(400, {'error': '操作数据格式无效。'})
                try:
                    deadline = time.monotonic() + self.server.request_timeout
                    raw = bytearray()
                    while len(raw) < length:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError('Body deadline')
                        self.connection.settimeout(remaining)
                        chunk = self.rfile.read1(min(65536, length - len(raw)))
                        if not chunk:
                            break
                        raw.extend(chunk)
                except TimeoutError:
                    return self.send(408, {'error': '操作数据接收超时，进度未改变。'})
                if len(raw) != length:
                    return self.send(400, {'error': '操作数据不完整，进度未改变。'})
                payload = strict_json(raw)
                if not isinstance(payload, dict):
                    raise ValueError('payload')
                if tuning:
                    return self.send(200, lab.apply(payload))
                if self.path in ('/api/load', '/api/command'):
                    headers = self.headers.get_all('X-TK2-Observer-View', [])
                    tokens = VIEW_CACHE_REQUEST.fullmatch(headers[0]) if len(headers) == 1 else None
                    if headers and (tokens is None or tokens['scenarios'] is None):
                        return self.send(400, {'error': '视图缓存标识无效。'})
                    view = campaign_view(self.path, payload, tokens)
                elif self.path == '/api/logistics-preview':
                    view = game.preview_logistics(payload)
                elif self.path == '/api/regional-market-preview':
                    view = game.preview_regional_market(payload)
                elif self.path == '/api/strategic-granary-preview':
                    view = game.preview_strategic_granary(payload)
                elif self.path == '/api/infrastructure-preview':
                    view = game.preview_infrastructure(payload)
                else:
                    view = game.preview_transfer(payload)
                self.send(200, view)
            except GameError as exc:
                self.send(exc.status, {'error': str(exc)})
            except (ValueError, TypeError, KeyError, RecursionError):
                message = (INVALID_SAVE_MESSAGE if self.path == '/api/load' else
                           '输入或存档不符合当前规则，进度未改变。')
                self.send(400, {'error': message})
            except (ConnectionError, TimeoutError):
                pass
            except Exception:
                traceback.print_exc()
                self.send(500, {'error': '操作未完成，请核对当前进度后重试。'})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8878)
    parser.add_argument('--audit-log', type=Path)
    parser.add_argument('--test-lab', action='store_true', help='Local parameter panel. Disables cloud and isolates saves.')
    args = parser.parse_args()
    if args.test_lab:
        import os
        os.environ['MARCH_CORE_BACKEND'] = 'python'
    audit = AuditLog() if args.audit_log else None

    def audit_hook(event, values):
        if event == 'open':
            path = str(values[0])
            if any(part in Path(path).parts for part in ('.toolchain', '.venv-trace', 'analysis')) or Path(path).suffix.lower() in {'.nes', '.state'}:
                audit.record('denied_access', path[:2048])
                raise PermissionError('Forbidden original runtime input: ' + path)
            audit.record('file_opens', {'path': path[:2048], 'mode': str(values[1])[:32]})
        elif event == 'import':
            name = str(values[0])
            if name == 'py65' or name.startswith(('py65.', 'recovered.')):
                audit.record('denied_access', name[:256])
                raise ImportError('Forbidden runtime module: ' + name)
            audit.record('imports', name[:256])
    if args.audit_log:
        sys.addaudithook(audit_hook)
    sys.path.insert(0, str(ROOT / 'source'))
    from remake.session import CampaignSession, configure_game_process
    configure_game_process()
    from remake.cloud_config import public_config, content_security_policy
    cloud_config = dict(enabled=False, slots=5) if args.test_lab else public_config(HERE / 'config/cloud-save-public.json')
    cloud_csp = content_security_policy(cloud_config)
    game = CampaignSession([HERE / 'data' / name for name in playable_catalogs()],
                           record_journal=bool(args.audit_log), preview_historical_women=True)
    static = {'/': ('index.html', 'text/html; charset=utf-8'),
              '/favicon.ico': ('favicon.ico', 'image/x-icon'),
              '/favicon.svg': ('favicon.svg', 'image/svg+xml'),
              '/assets/site-icon-32.png': ('assets/site-icon-32.png', 'image/png'),
              '/assets/site-icon-180.png': ('assets/site-icon-180.png', 'image/png'),
              '/loading-cover.js': ('loading-cover.js', 'text/javascript; charset=utf-8'),
              '/loading-cover.css': ('loading-cover.css', 'text/css; charset=utf-8'),
              '/assets/loading/4k/river-dusk.webp': ('assets/loading/4k/river-dusk.webp', 'image/webp'),
              '/assets/loading/4k/winter-beacon.webp': ('assets/loading/4k/winter-beacon.webp', 'image/webp'),
              '/assets/loading/4k/red-fleet.webp': ('assets/loading/4k/red-fleet.webp', 'image/webp'),
              '/assets/loading/4k/spring-town.webp': ('assets/loading/4k/spring-town.webp', 'image/webp'),
              '/assets/loading/refined/river-dusk.webp': ('assets/loading/refined/river-dusk.webp', 'image/webp'),
              '/assets/loading/refined/winter-beacon.webp': ('assets/loading/refined/winter-beacon.webp', 'image/webp'),
              '/assets/loading/refined/red-fleet.webp': ('assets/loading/refined/red-fleet.webp', 'image/webp'),
              '/assets/loading/refined/spring-town.webp': ('assets/loading/refined/spring-town.webp', 'image/webp'),
              '/assets/loading/river-dusk.webp': ('assets/loading/river-dusk.webp', 'image/webp'),
              '/assets/loading/winter-beacon.webp': ('assets/loading/winter-beacon.webp', 'image/webp'),
              '/assets/loading/red-fleet.webp': ('assets/loading/red-fleet.webp', 'image/webp'),
              '/assets/loading/spring-town.webp': ('assets/loading/spring-town.webp', 'image/webp'),
              '/assets/loading/cover.png': ('assets/loading/cover.png', 'image/png'),
              '/assets/loading/march-rider-v2.png': ('assets/loading/march-rider-v2.png', 'image/png'),
              '/assets/loading/march-infantry-v2.png': ('assets/loading/march-infantry-v2.png', 'image/png'),
              '/save-transfer.js': ('save-transfer.js', 'text/javascript; charset=utf-8'),
              '/cloud-save.js': ('cloud-save.js', 'text/javascript; charset=utf-8'),
              '/cloud-recovery.js': ('cloud-recovery.js', 'text/javascript; charset=utf-8'),
              '/cloud-save-ui.js': ('cloud-save-ui.js', 'text/javascript; charset=utf-8'),
              '/cloud-save.css': ('cloud-save.css', 'text/css; charset=utf-8'),
              '/vendor/supabase.min.js': ('vendor/supabase.min.js', 'text/javascript; charset=utf-8'),
              '/vendor/supabase-LICENSES.txt': ('vendor/supabase-LICENSES.txt', 'text/plain; charset=utf-8'),
              '/lineage-data.js': ('lineage-data.js', 'text/javascript; charset=utf-8'),
              '/lineage.js': ('lineage.js', 'text/javascript; charset=utf-8'),
              '/lineage.css': ('lineage.css', 'text/css; charset=utf-8'),
              '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
              '/battle-view.js': ('battle-view.js', 'text/javascript; charset=utf-8'),
              '/tutorial.js': ('tutorial.js', 'text/javascript; charset=utf-8'),
              '/tutorial.css': ('tutorial.css', 'text/css; charset=utf-8'),
              '/autosave.js': ('autosave.js', 'text/javascript; charset=utf-8'),
              '/view-cache.js': ('view-cache.js', 'text/javascript; charset=utf-8'),
              '/map-relief.js': ('map-relief.js', 'text/javascript; charset=utf-8'),
              '/map-corridors.js': ('map-corridors.js', 'text/javascript; charset=utf-8'),
              '/map-registration.js': ('map-registration.js', 'text/javascript; charset=utf-8'),
              '/map-geography.js': ('map-geography.js', 'text/javascript; charset=utf-8'),
              '/land-chart.js': ('land-chart.js', 'text/javascript; charset=utf-8'),
              '/world-chart.js': ('world-chart.js', 'text/javascript; charset=utf-8'),
              '/map-river-curves.js': ('map-river-curves.js', 'text/javascript; charset=utf-8'),
              '/project-map.js': ('project-map.js', 'text/javascript; charset=utf-8'),
              '/map-geo-bridges.js': ('map-geo-bridges.js', 'text/javascript; charset=utf-8'),
              '/assets/map-geographic-preview.webp': ('assets/map-geographic-preview.webp', 'image/webp'),
              '/map-administration.js': ('map-administration.js', 'text/javascript; charset=utf-8'),
              '/map-history-data.js': ('map-history-data.js', 'text/javascript; charset=utf-8'),
              '/map-canal-data.js': ('map-canal-data.js', 'text/javascript; charset=utf-8'),
              '/map-canal-art.js': ('map-canal-art.js', 'text/javascript; charset=utf-8'),
              '/map-canal-beds.js': ('map-canal-beds.js', 'text/javascript; charset=utf-8'),
              '/map-canals.js': ('map-canals.js', 'text/javascript; charset=utf-8'),
              '/map-history.js': ('map-history.js', 'text/javascript; charset=utf-8'),
              '/map-history.css': ('map-history.css', 'text/css; charset=utf-8'),
              '/map-extent.js': ('map-extent.js', 'text/javascript; charset=utf-8'),
              '/assets/map-wide.webp': ('assets/map-wide.webp', 'image/webp'),
              '/assets/map-wide-land.png': ('assets/map-wide-land.png', 'image/png'),
              '/assets/map-wide-spring.webp': ('assets/map-wide-spring.webp', 'image/webp'),
              '/assets/map-wide-summer.webp': ('assets/map-wide-summer.webp', 'image/webp'),
              '/assets/map-wide-autumn.webp': ('assets/map-wide-autumn.webp', 'image/webp'),
              '/assets/map-wide-winter.webp': ('assets/map-wide-winter.webp', 'image/webp'),
              '/map-road-field.js': ('map-road-field.js', 'text/javascript; charset=utf-8'),
              '/map-bridge-banks.js': ('map-bridge-banks.js', 'text/javascript; charset=utf-8'),
              '/map-bridge-fit.js': ('map-bridge-fit.js', 'text/javascript; charset=utf-8'),
              '/map-fort-sites.js': ('map-fort-sites.js', 'text/javascript; charset=utf-8'),
              '/map-harbour-data.js': ('map-harbour-data.js', 'text/javascript; charset=utf-8'),
              '/map-d22-412.js': ('map-d22-412.js', 'text/javascript; charset=utf-8'),
              '/map-d22-412-data.js': ('map-d22-412-data.js', 'text/javascript; charset=utf-8'),
              '/assets/map-d22-412.webp': ('assets/map-d22-412.webp', 'image/webp'),
              '/map-harbours.js': ('map-harbours.js', 'text/javascript; charset=utf-8'),
              '/map-rim-districts.js': ('map-rim-districts.js', 'text/javascript; charset=utf-8'),
              '/map-rim-data.js': ('map-rim-data.js', 'text/javascript; charset=utf-8'),
              '/map-rim.js': ('map-rim.js', 'text/javascript; charset=utf-8'),
              '/map-ice-surfaces.js': ('map-ice-surfaces.js', 'text/javascript; charset=utf-8'),
              '/map-survey.js': ('map-survey.js', 'text/javascript; charset=utf-8'),
              '/map-silk-road.js': ('map-silk-road.js', 'text/javascript; charset=utf-8'),
              '/map-india.js': ('map-india.js', 'text/javascript; charset=utf-8'),
              '/map-xiyu.js': ('map-xiyu.js', 'text/javascript; charset=utf-8'),
              '/map-zhouhu.js': ('map-zhouhu.js', 'text/javascript; charset=utf-8'),
              '/map-storms.js': ('map-storms.js', 'text/javascript; charset=utf-8'),
              '/map-border-curves.js': ('map-border-curves.js', 'text/javascript; charset=utf-8'),
              '/map-coasts.js': ('map-coasts.js', 'text/javascript; charset=utf-8'),
              '/map-shores.js': ('map-shores.js', 'text/javascript; charset=utf-8'),
              '/map-survey-view.js': ('map-survey-view.js', 'text/javascript; charset=utf-8'),
              '/map-ice.js': ('map-ice.js', 'text/javascript; charset=utf-8'),
              '/map-road-survey.js': ('map-road-survey.js', 'text/javascript; charset=utf-8'),
              '/map-gis.js': ('map-gis.js', 'text/javascript; charset=utf-8'),
              '/map-gis-data.js': ('map-gis-data.js', 'text/javascript; charset=utf-8'),
              '/map-chronology.js': ('map-chronology.js', 'text/javascript; charset=utf-8'),
              '/map-road-fit.js': ('map-road-fit.js', 'text/javascript; charset=utf-8'),
              '/map-roadside.js': ('map-roadside.js', 'text/javascript; charset=utf-8'),
              '/map-estuaries.js': ('map-estuaries.js', 'text/javascript; charset=utf-8'),
              '/assets/map-estuaries.webp': ('assets/map-estuaries.webp', 'image/webp'),
              '/map-canvas.js': ('map-canvas.js', 'text/javascript; charset=utf-8'),
              '/assets/map-d22.png': ('assets/map-d22.png', 'image/png'),
              '/map-lambert.js': ('map-lambert.js', 'text/javascript; charset=utf-8'),
              '/map-landscape.js': ('map-landscape.js', 'text/javascript; charset=utf-8'),
              '/map-realms.js': ('map-realms.js', 'text/javascript; charset=utf-8'),
              '/map-military.js': ('map-military.js', 'text/javascript; charset=utf-8'),
              '/map-grain.js': ('map-grain.js', 'text/javascript; charset=utf-8'),
              '/map-commerce.js': ('map-commerce.js', 'text/javascript; charset=utf-8'),
              '/map-people.js': ('map-people.js', 'text/javascript; charset=utf-8'),
              '/map-topics.js': ('map-topics.js', 'text/javascript; charset=utf-8'),
              '/map-disasters.js': ('map-disasters.js', 'text/javascript; charset=utf-8'),
              '/map-render-cache.js': ('map-render-cache.js', 'text/javascript; charset=utf-8'),
              '/i18n.js': ('i18n.js', 'text/javascript; charset=utf-8'),
              '/calendar.js': ('calendar.js', 'text/javascript; charset=utf-8'),
              '/audio.js': ('audio.js', 'text/javascript; charset=utf-8'),
              '/dialogue.js': ('dialogue.js', 'text/javascript; charset=utf-8'),
              '/events.js': ('events.js', 'text/javascript; charset=utf-8'),
              '/events.css': ('events.css', 'text/css; charset=utf-8'),
              '/original-ui.js': ('original-ui.js', 'text/javascript; charset=utf-8'),
              '/original-ui.css': ('original-ui.css', 'text/css; charset=utf-8'),
              '/court.css': ('court.css', 'text/css; charset=utf-8'),
              '/campaign-ui.css': ('campaign-ui.css', 'text/css; charset=utf-8'),
              '/campaign-ui.js': ('campaign-ui.js', 'text/javascript; charset=utf-8'),
              '/assets/court/red-cliffs.webp': ('assets/court/red-cliffs.webp', 'image/webp'),
              '/assets/controls/action-disabled.svg': ('assets/controls/action-disabled.svg', 'image/svg+xml'),
              '/assets/controls/action-hover.svg': ('assets/controls/action-hover.svg', 'image/svg+xml'),
              '/assets/controls/back.svg': ('assets/controls/back.svg', 'image/svg+xml'),
              '/assets/controls/campaign.svg': ('assets/controls/campaign.svg', 'image/svg+xml'),
              '/assets/controls/chapter-disabled.svg': ('assets/controls/chapter-disabled.svg', 'image/svg+xml'),
              '/assets/controls/chapter-hover.svg': ('assets/controls/chapter-hover.svg', 'image/svg+xml'),
              '/assets/controls/chapter-normal.svg': ('assets/controls/chapter-normal.svg', 'image/svg+xml'),
              '/assets/controls/chapter-selected.svg': ('assets/controls/chapter-selected.svg', 'image/svg+xml'),
              '/assets/controls/city.svg': ('assets/controls/city.svg', 'image/svg+xml'),
              '/assets/controls/date.svg': ('assets/controls/date.svg', 'image/svg+xml'),
              '/assets/controls/ruler.svg': ('assets/controls/ruler.svg', 'image/svg+xml'),
              '/assets/controls/settings.svg': ('assets/controls/settings.svg', 'image/svg+xml'),
              '/assets/controls/shortcut-disabled.svg': ('assets/controls/shortcut-disabled.svg', 'image/svg+xml'),
              '/assets/controls/shortcut-hover.svg': ('assets/controls/shortcut-hover.svg', 'image/svg+xml'),
              '/assets/controls/tabs.svg': ('assets/controls/tabs.svg', 'image/svg+xml'),
              '/assets/controls/outer.svg': ('assets/controls/outer.svg', 'image/svg+xml'),
              '/assets/controls/emblems.webp': ('assets/controls/emblems.webp', 'image/webp'),
              '/assets/controls/emblems-normal.svg': ('assets/controls/emblems-normal.svg', 'image/svg+xml'),
              '/assets/controls/emblems-selected.svg': ('assets/controls/emblems-selected.svg', 'image/svg+xml'),
              '/assets/controls/finial.webp': ('assets/controls/finial.webp', 'image/webp'),
              '/assets/controls/gilt.webp': ('assets/controls/gilt.webp', 'image/webp'),
              '/assets/controls/standard.webp': ('assets/controls/standard.webp', 'image/webp'),
              '/assets/controls/portrait-knot.svg': ('assets/controls/portrait-knot.svg', 'image/svg+xml'),
              '/assets/controls/main-selected.svg': ('assets/controls/main-selected.svg', 'image/svg+xml'),
              '/assets/controls/start-selected.svg': ('assets/controls/start-selected.svg', 'image/svg+xml'),
              '/assets/controls/turn-selected.svg': ('assets/controls/turn-selected.svg', 'image/svg+xml'),
              '/assets/controls/shortcut-normal.svg': ('assets/controls/shortcut-normal.svg', 'image/svg+xml'),
              '/assets/controls/shortcut-selected.svg': ('assets/controls/shortcut-selected.svg', 'image/svg+xml'),
              '/assets/controls/action-normal.svg': ('assets/controls/action-normal.svg', 'image/svg+xml'),
              '/assets/controls/action-selected.svg': ('assets/controls/action-selected.svg', 'image/svg+xml'),
              '/assets/court/frame.svg': ('assets/court/frame.svg', 'image/svg+xml'),
              '/assets/court/cao.webp': ('assets/court/cao.webp', 'image/webp'),
              '/assets/court/resources.webp': ('assets/court/resources.webp', 'image/webp'),
              '/assets/ui20/title.webp': ('assets/ui20/title.webp', 'image/webp'),
              '/assets/ui20/menu.webp': ('assets/ui20/menu.webp', 'image/webp'),
              '/assets/ui20/surfaces.webp': ('assets/ui20/surfaces.webp', 'image/webp'),
              '/assets/ui20/court-rulers.webp': ('assets/ui20/court-rulers.webp', 'image/webp'),
              '/assets/court-orders.webp': ('assets/court-orders.webp', 'image/webp'),
              '/assets/court-rulers.webp': ('assets/court-rulers.webp', 'image/webp'),
              '/command-menu.css': ('command-menu.css', 'text/css; charset=utf-8'),
              '/equipment-ui.css': ('equipment-ui.css', 'text/css; charset=utf-8'),
              '/facilities-ui.css': ('facilities-ui.css', 'text/css; charset=utf-8'),
              '/officer-choice.js': ('officer-choice.js', 'text/javascript; charset=utf-8'),
              '/officer-selection.js': ('officer-selection.js', 'text/javascript; charset=utf-8'),
              '/civil-staff.js': ('civil-staff.js', 'text/javascript; charset=utf-8'),
              '/domestic.js': ('domestic.js', 'text/javascript; charset=utf-8'),
              '/strategy.js': ('strategy.js', 'text/javascript; charset=utf-8'),
              '/realm-management.js': ('realm-management.js', 'text/javascript; charset=utf-8'),
              '/realm-management.css': ('realm-management.css', 'text/css; charset=utf-8'),
              '/diplomatic-exchange.js': ('diplomatic-exchange.js', 'text/javascript; charset=utf-8'),
              '/diplomacy.js': ('diplomacy.js', 'text/javascript; charset=utf-8'),
              '/treasury.js': ('treasury.js', 'text/javascript; charset=utf-8'),
              '/facilities.js': ('facilities.js', 'text/javascript; charset=utf-8'),
              '/city-development.js': ('city-development.js', 'text/javascript; charset=utf-8'),
              '/equipment.js': ('equipment.js', 'text/javascript; charset=utf-8'),
              '/battle-preview.html': ('battle-preview.html', 'text/html; charset=utf-8'),
              '/battle-preview.css': ('battle-preview.css', 'text/css; charset=utf-8'),
              '/battle-preview.js': ('battle-preview.js', 'text/javascript; charset=utf-8'),
              '/battle-land.js': ('battle-land.js', 'text/javascript; charset=utf-8'),
              '/assets/warfield/ground.webp': ('assets/warfield/ground.webp', 'image/webp'),
              '/assets/warfield/terrain.webp': ('assets/warfield/terrain.webp', 'image/webp'),
              '/battle-companies.js': ('battle-companies.js', 'text/javascript; charset=utf-8'),
              '/assets/warfield/companies.webp': ('assets/warfield/companies.webp', 'image/webp'),
              '/battle-encounter.js': ('battle-encounter.js', 'text/javascript; charset=utf-8'),
              '/assets/warfield/valley.webp': ('assets/warfield/valley.webp', 'image/webp'),
              '/battle-castle.js': ('battle-castle.js', 'text/javascript; charset=utf-8'),
              '/assets/warfield/works.webp': ('assets/warfield/works.webp', 'image/webp'),
              '/battle-flotilla.js': ('battle-flotilla.js', 'text/javascript; charset=utf-8'),
              '/assets/warfield/fleet.webp': ('assets/warfield/fleet.webp', 'image/webp'),
              '/assets/warfield/river.webp': ('assets/warfield/river.webp', 'image/webp'),
              '/assets/warfield/basin.webp': ('assets/warfield/basin.webp', 'image/webp'),
              '/battle-scene.js': ('battle-scene.js', 'text/javascript; charset=utf-8'),
              '/siege-ui.js': ('siege-ui.js', 'text/javascript; charset=utf-8'),
              '/battlefields.js': ('battlefields.js', 'text/javascript; charset=utf-8'),
              '/command-books.js': ('command-books.js', 'text/javascript; charset=utf-8'),
              '/order-confirm.js': ('order-confirm.js', 'text/javascript; charset=utf-8'),
              '/config/battlefield-city-bindings.json': ('config/battlefield-city-bindings.json', 'application/json; charset=utf-8'),
              '/battle-scene.css': ('battle-scene.css', 'text/css; charset=utf-8'),
              '/duel-appearance.js': ('duel-appearance.js', 'text/javascript; charset=utf-8'),
              '/config/duel-appearances.json': ('config/duel-appearances.json', 'application/json; charset=utf-8'),
              '/route-options.js': ('route-options.js', 'text/javascript; charset=utf-8'),
              '/assets/audio/index.json': ('assets/audio/index.json', 'application/json; charset=utf-8'),
              '/assets/audio/effects.json': ('assets/audio/effects.json', 'application/json; charset=utf-8'),
              '/assets/audio/original/title.mp3': ('assets/audio/original/title.mp3', 'audio/mpeg'),
              '/assets/audio/original/strategy.mp3': ('assets/audio/original/strategy.mp3', 'audio/mpeg'),
              '/assets/audio/original/battle.mp3': ('assets/audio/original/battle.mp3', 'audio/mpeg'),
              '/assets/audio/original/duel.mp3': ('assets/audio/original/duel.mp3', 'audio/mpeg'),
              '/march-core.js': ('march-core.js', 'text/javascript; charset=utf-8'),
              '/march-abi.js': ('march-abi.js', 'text/javascript; charset=utf-8'),
              '/march-worker.js': ('march-worker.js', 'text/javascript; charset=utf-8'),
              '/wasm/march_core.wasm': ('wasm/march_core.wasm', 'application/wasm'),
              '/wasm/THIRD-PARTY-LICENSES.txt': ('wasm/THIRD-PARTY-LICENSES.txt', 'text/plain; charset=utf-8'),
              '/wasm/manifest.json': ('wasm/manifest.json', 'application/json; charset=utf-8'),
              '/map-layers.js': ('map-layers.js', 'text/javascript; charset=utf-8'),
              '/map-navigation.js': ('map-navigation.js', 'text/javascript; charset=utf-8'),
              '/layout.js': ('layout.js', 'text/javascript; charset=utf-8'),
              '/march-supply.js': ('march-supply.js', 'text/javascript; charset=utf-8'),
              '/battle-supply.js': ('battle-supply.js', 'text/javascript; charset=utf-8'),
              '/tactic-effects.js': ('tactic-effects.js', 'text/javascript; charset=utf-8'),
              '/map-terrain.js': ('map-terrain.js', 'text/javascript; charset=utf-8'),
              '/locales/zh-hant.json': ('locales/zh-hant.json', 'application/json; charset=utf-8'),
              '/locales/ui-ja.json': ('locales/ui-ja.json', 'application/json; charset=utf-8'),
              '/locales/messages-ja.json': ('locales/messages-ja.json', 'application/json; charset=utf-8'),
              '/locales/opencc/LICENSE': ('locales/opencc/LICENSE', 'text/plain; charset=utf-8'),
              '/style.css': ('style.css', 'text/css; charset=utf-8'),
              '/assets/map.png': ('assets/map.png', 'image/png'),
              '/assets/map-clean.png': ('assets/map-clean.png', 'image/png'),
              '/assets/map-basin.png': ('assets/map-basin.png', 'image/png'),
              '/assets/map-campaign.png': ('assets/map-campaign.png', 'image/png'),
              '/assets/map-navigation.png': ('assets/map-navigation.png', 'image/png'),
              '/assets/map-road-centers.png': ('assets/map-road-centers.png', 'image/png'),
              '/assets/map-city-ground.png': ('map-source/hydrology-ground.png', 'image/png'),
              '/assets/map-spring.webp': ('assets/map-spring.webp', 'image/webp'),
              '/assets/map-summer.webp': ('assets/map-summer.webp', 'image/webp'),
              '/assets/map-autumn.webp': ('assets/map-autumn.webp', 'image/webp'),
              '/assets/map-winter.webp': ('assets/map-winter.webp', 'image/webp'),
              '/assets/map-land.png': ('assets/map-land.png', 'image/png'),
              '/assets/map-river-boat.webp': ('assets/map-river-boat.webp', 'image/webp'),
              '/assets/map-river-guard.webp': ('assets/map-river-guard.webp', 'image/webp'),
              '/assets/map-sea-tower.webp': ('assets/map-sea-tower.webp', 'image/webp'),
              '/assets/map-quay-sea.webp': ('assets/map-quay-sea.webp', 'image/webp'),
              '/assets/map-quay-river.webp': ('assets/map-quay-river.webp', 'image/webp'),
              '/assets/map-quay-ferry.webp': ('assets/map-quay-ferry.webp', 'image/webp'),
              '/assets/map-sea-junk.webp': ('assets/map-sea-junk.webp', 'image/webp'),
              '/assets/map-canal-ripples.webp': ('assets/map-canal-ripples.webp', 'image/webp'),
              '/assets/map-fort-normal.webp': ('assets/map-fort-normal.webp', 'image/webp'),
              '/assets/map-fort-large.webp': ('assets/map-fort-large.webp', 'image/webp'),
              '/assets/map-fort-giant.webp': ('assets/map-fort-giant.webp', 'image/webp'),
              '/assets/map-fort-outpost.webp': ('assets/map-fort-outpost.webp', 'image/webp'),
              '/assets/map-regions.webp': ('assets/map-regions.webp', 'image/webp'),
              '/assets/map-western-range.png': ('assets/map-western-range.png', 'image/png'),
              '/assets/city-positions.json': ('assets/city-positions.json', 'application/json; charset=utf-8'),
              '/assets/officer-biographies.json': ('assets/officer-biographies.json', 'application/json; charset=utf-8'),
              '/assets/controls/jade.svg': ('assets/controls/jade.svg', 'image/svg+xml'),
              '/assets/controls/difficulty.svg': ('assets/controls/difficulty.svg', 'image/svg+xml'),
              '/assets/controls/hammered.png': ('assets/controls/hammered.png', 'image/png'),
              '/assets/court-kai.woff': ('assets/court-kai.woff', 'font/woff'),
              '/assets/court-inscription.woff': ('assets/court-inscription.woff', 'font/woff'),
              '/assets/court-inscription-text.woff2': ('assets/court-inscription-text.woff2', 'font/woff2'),
              '/assets/storm-bands.webp': ('assets/storm-bands.webp', 'image/webp'),
              '/assets/storm-cirrus.webp': ('assets/storm-cirrus.webp', 'image/webp'),
              '/assets/shipporimincho-600.woff2': ('assets/shipporimincho-600.woff2', 'font/woff2'),
              '/assets/notoserifjp-500.woff2': ('assets/notoserifjp-500.woff2', 'font/woff2'),
              '/assets/shipporimincho-OFL.txt': ('assets/shipporimincho-OFL.txt', 'text/plain; charset=utf-8'),
              '/assets/notoserifjp-OFL.txt': ('assets/notoserifjp-OFL.txt', 'text/plain; charset=utf-8'),
              '/assets/court-brush-jp.woff2': ('assets/court-brush-jp.woff2', 'font/woff2'),
              '/assets/court-reading.woff2': ('assets/court-reading.woff2', 'font/woff2'),
              '/assets/court-miu.woff': ('assets/court-miu.woff', 'font/woff'),
              '/assets/unifont.woff': ('assets/unifont.woff', 'font/woff')}
    static.update(regional_art_static_assets())
    static.update(painted_portrait_static_assets())
    static.update(frontier_portrait_static_assets())
    static.update(audio_effect_static_assets())
    static.update(original_ui_static_assets())
    static.update(event_scene_static_assets())
    static.update(historical_cover_static_assets())
    static.update(court_ruler_static_assets())
    static.update(equipment_icon_static_assets())
    static.update(battle_static_assets())
    static.update(siege_static_assets())
    static.update(battle_marker_static_assets())
    static.update(soldier_combat_static_assets())
    static.update(battlefield_static_assets())
    static.update(map_detail_static_assets())
    static.update(map_canal_static_assets())
    static.update(enhanced_battle_static_assets())

    lab = TestBench(game) if args.test_lab else None
    if lab:
        static['/test-lab.js'] = ('test-lab.js','text/javascript; charset=utf-8')
        static['/test-lab.css'] = ('test-lab.css','text/css; charset=utf-8')
    Handler = make_handler(game, cloud_config, cloud_csp, static, audit, lab=lab)

    server = GameHTTPServer(('127.0.0.1', args.port), Handler)
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    print(f'本地试玩：http://127.0.0.1:{server.server_address[1]}/', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if args.audit_log:
            report = audit.snapshot()
            report['loaded_modules'] = {name: getattr(module, '__file__', None)
                                       for name, module in sorted(sys.modules.items())}
            report['game_journal'] = game.journal
            report['final_revision'] = game.revision
            report['final_state'] = game.to_dict()
            args.audit_log.parent.mkdir(parents=True, exist_ok=True)
            args.audit_log.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()

"""Public works chronology. Dates of service and cost model are game data.

One shared calendar, independent of ownership, turn order and event replay.
Before disaster rules 19 the works budget is informational only.
"""
from typing import NamedTuple


class Work(NamedTuple):
    name: str
    start: tuple[int, int]
    months: int
    workers: int
    route: str
    note: str
    japanese: str
    source: str
    scene: str
    # New navigation corridors are approximate chart control points. An empty
    # course denotes a repair or a pre-existing compiled geographic route.
    course: tuple = ()
    via: tuple = ()

    @property
    def opens(self):
        year, month = divmod(self.start[0]*12+self.start[1]-1+self.months, 12)
        return year, month+1

    @property
    def gold(self):
        return (self.months*self.workers+99)//100


WORKS = {
    'sui': Work('睢陽渠', (202, 1), 3, 4000, 'chenliu:liang',
                '建安七年正月，曹操在浚儀治睢陽渠。整修既有汴渠支段，施工時仍可通行。',
                '建安七年正月、曹操は浚儀で睢陽渠を改修。既存の汴渠支線は工事中も通行できる。', 'cao', 'sui'),
    'bai': Work('白溝', (204, 1), 3, 6000, 'wei:qinghe',
                '建安九年正月，遏淇水入白溝，為河北軍糧開路。',
                '建安九年正月、淇水を堰き止めて白溝に導き、河北への兵糧輸送を図る。', 'cao', 'north'),
    'pinglu': Work('平虜渠', (206, 1), 4, 8000, 'hejian:zhangwu',
                   '建安十一年，自滹沱通泒水，為北征備漕。',
                   '建安十一年、滹沱水と泒水を結び、北征の補給路を整える。', 'cao', 'pinglu'),
    'quan': Work('泉州渠', (206, 1), 5, 8500, 'yan:yuyang',
                 '建安十一年，接泃口與潞河。此泉州在今津冀，非福建。',
                 '建安十一年、泃口と潞河を結ぶ。泉州は今の天津付近で、福建ではない。', 'cao', 'quan'),
    'xin': Work('新河', (206, 5), 6, 9500, 'yuyang:youbeiping',
                '繫於建安十一年，續泉州渠以東水道，向濡水延伸。線位推定。',
                '建安十一年頃、泉州渠の東から濡水方面へ延ばす。経路は推定。', 'survey', 'xin',
                ((117.2,39.87),(117.45,39.72),(117.6,39.65),(117.92,39.68),(118.28,39.6),(118.72,39.7))),
    'li': Work('利漕渠', (213, 9), 3, 5000, 'wei:guangping',
               '建安十八年九月，引漳水入白溝，鄴城得通河運。',
               '建安十八年九月、漳水を白溝に引き、鄴の漕運を改善。', 'cao', 'li',
               ((114.53,36.31),(114.64,36.38),(114.81,36.43),(114.92,36.52),(114.81,36.62),(114.64,36.69))),
    'jia': Work('賈侯渠', (221, 3), 4, 4500, 'yingchuan:runan',
                '黃初年間，通洧水與汝水。確切開工年未詳。',
                '黄初年間、洧水と汝水を連絡。着工年は未詳。', 'survey', 'jia',
                ((113.96,34.12),(114.19,34.06),(114.35,33.95),(114.3,33.68),(114.4,33.47),(114.45,33.01))),
    'taolu': Work('討虜渠', (224, 2), 5, 6500, 'yingchuan:yiyang_runan',
                  '黃初年間，通汝、潁二水，便於南運。確切開工年未詳。',
                  '黄初年間、汝水と潁水を結ぶ。着工年は未詳。', 'survey', 'taolu',
                  ((113.95,34.02),(114.08,33.87),(114.1,33.68),(114.03,33.52),(113.96,33.29),(114.46,32.97),(114.94,32.21)), ('runan',)),
    'baima': Work('白馬渠', (238, 2), 4, 5500, 'qinghe:julu',
                  '景初二年前後，與魯口渠同屬漳、滹沱、泒水間的北方渠網。分段位置推定。',
                  '景初二年頃、魯口渠とともに漳水・滹沱水・泒水を結ぶ。区間は推定。', 'survey', 'baima',
                  ((115.72,37.08),(115.56,37.23),(115.49,37.45),(115.23,37.53),(115.02,37.74))),
    'lukou': Work('魯口渠', (238, 4), 5, 6000, 'anping:hejian',
                  '景初二年前後，整通魯口一帶北運水路。分段位置推定。',
                  '景初二年頃、魯口付近の北方輸送路を整備。区間は推定。', 'survey', 'lukou',
                  ((115.55,37.98),(115.63,38.16),(115.78,38.22),(115.9,38.25),(116.1,38.27))),
    'bian': Work('汴渠整修・廣漕渠', (241, 4), 12, 16000, 'henan:chenliu',
                 '《鄧艾傳》繫開廣漕渠於正始二年，《晉書》三年三月記奏穿、引河入汴。合併模擬，槽渠不另計費。',
                 '『鄧艾伝』は正始二年、『晋書』は三年三月に黄河から汴渠への工事を記す。関連工事を一括計上。', 'deng', 'grain',
                 ((112.61,34.73),(112.92,34.83),(113.26,34.88),(113.42,34.84),(113.76,34.76),(114.09,34.72),(114.51,34.71))),
    'huaiyang': Work('廣淮陽渠', (243, 2), 8, 10500, 'qiao:ruyin',
                     '正始四年，與百尺渠並修，通淮潁、灌屯田。三百餘里為配套工程合記。',
                     '正始四年、百尺渠とともに淮・潁を結び屯田を潤す。三百余里は関連工事全体の記録。', 'food', 'huaiyang',
                     ((115.78,33.85),(115.82,33.55),(115.97,33.41),(115.93,33.12),(115.82,32.87))),
    'baichi': Work('百尺渠', (243, 3), 6, 7500, 'runan:yiyang_runan',
                   '正始四年，修渠興陂以濟軍儲。史載屯田兵額不可當作鑿渠人數。',
                   '正始四年、軍糧を蓄えるため水路と溜池を整備。屯田兵の数と工事人数は区別する。', 'food', 'baichi',
                   ((114.45,33.01),(114.35,33.16),(114.28,33.23),(114.6,33.12),(114.91,32.97),(115.06,32.6),(114.94,32.21))),
    'pogang': Work('破崗瀆・句容中道', (245, 8), 10, 30000, 'danyang:wujun',
                   '赤烏八年八月，陳勳率屯田及作士三萬鑿句容中道。設埭分級蓄水，漕船得避大江風濤。',
                   '赤烏八年八月、陳勲が屯田兵・作士三万人を率いて句容中道を掘る。堰で水位を調節し、長江の風波を避ける。', 'wu', 'south',
                   ((118.86,32.01),(119.07,31.95),(119.2,31.93),(119.37,31.96),(119.58,31.98),(119.86,31.77),(120.3,31.58),(120.62,31.3)), ('wuxing',)),
}


def _work_calendar():
    # Fixed during a process. No per-city scan of projects in income forecasts.
    calendar = {}
    for work in WORKS.values():
        a,b = work.route.split(':')
        cities = (a, *work.via, b)
        size, extra = divmod(work.workers, len(cities))
        for offset in range(work.months):
            year, month = divmod(work.start[0]*12 + work.start[1]-1 + offset, 12)
            for i, key in enumerate(cities):
                entry = (year, month+1, key)
                calendar[entry] = calendar.get(entry, 0) + size + int(i < extra)
    return calendar


_WORKERS = _work_calendar()


def _instalments():
    # Apportion cumulative gold before taking the difference. Neither the
    # three ten-day periods nor a third city can introduce a rounding loss.
    calendar = {}
    for key, work in WORKS.items():
        a, b = work.route.split(':')
        seats = (a, *work.via, b)
        start = work.start[0]*36 + (work.start[1]-1)*3
        periods = 3*work.months
        for i in range(periods):
            before = work.gold*i//periods
            after = work.gold*(i+1)//periods
            for j, city in enumerate(seats):
                cost = (after+j)//len(seats) - (before+j)//len(seats)
                if cost:
                    calendar.setdefault(start+i, []).append((key, city, cost))
    return calendar


_BILLS = _instalments()


def _period(state):
    return state.year*36 + (state.month-1)*3 + (state.day-1)//10


def settle(game, state, ledger):
    """Charge only the previous completed period, under the disaster clock."""
    if state.turn == 1:
        return
    for key, city_id, cost in _BILLS.get(_period(state)-1, ()):
        city = state.cities.get(city_id)
        if city is None or city.owner == 'neutral':
            continue
        paid = min(cost, city.gold)
        city.gold -= paid
        row = ledger.setdefault(key, {})
        row[city_id] = row.get(city_id, 0) + paid
        if state.player in (city.owner, 'observer'):
            name = game.catalog.map_cities[city_id]['name']
            game._note(state, f'{WORKS[key].name} · {name} 本旬支出 {paid} 金，公帑補足 {cost-paid} 金。')


def validate(state, ledger):
    if type(ledger) is not dict or not ledger.keys() <= WORKS.keys():
        raise ValueError('Canal treasury')
    end = _period(state)
    # Never infer historical ownership from the current flag.
    for key, row in ledger.items():
        work = WORKS[key]
        start = work.start[0]*36 + (work.start[1]-1)*3
        a, b = work.route.split(':')
        seats = (a, *work.via, b)
        def billed(t, j):
            elapsed = max(0, min(t-start, work.months*3))
            return (work.gold*elapsed//(work.months*3)+j)//len(seats)
        if type(row) is not dict or not row or not row.keys() <= set(seats):
            raise ValueError('Invalid canal treasury districts')
        for j, seat in enumerate(seats):
            if seat in row:
                amount = row[seat]
                maximum = billed(end,j) - billed(end-state.turn+1,j)
                if type(amount) is not int or not 0 <= amount <= maximum or maximum == 0:
                    raise ValueError('Canal payment outside construction period')


def workers(key, date):
    return _WORKERS.get((*date, key), 0)


def kind(key):
    return 'historical_canal_' + key


def configure(data):
    """Materialize the static chart once at catalog load. Never edit the
    published JSON or the dates of an already legal legacy departure.
    """
    from copy import deepcopy
    from .estuary_data import CANALS, PASSAGES
    if 'transit_control' not in data:
        # Source-only rosters and pre-timing catalogs have no compiled legs.
        return
    sea = {r['id']:r for r in data.get('sea_routes',())}
    if 'xindu:liaodong:sea' not in sea or PASSAGES[0][0]['id'] in sea:
        return

    def add(r,via):
        data['travel_routes'].append(r)
        data[r['mode']+'_routes'].append(r)
        if via:
            data['transit_control'][r['id']] = [r['from'],r['to'],*via]

    for row,refs,via in PASSAGES:
        draw,metrics = [],[]
        for ident,i,reverse in refs:
            src = sea[ident]
            leg = src['draw'][i]
            draw.append(dict(leg,points=leg['points'][::-1]) if reverse else leg)
            metrics.append(src['timing_geometry']['parts'][i])
        r = dict(row,draw=draw,timing_geometry=dict(schema='tk2-route-timing-v1',parts=metrics),
                 history=src['history'])
        add(r,via)
        data['sea_links'].append([r['from'],r['to']])
    for row,via in CANALS:
        add(deepcopy(row),via)

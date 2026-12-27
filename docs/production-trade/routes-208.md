# 赤壁開局的八條商路試算

[返回設計案](README.md) · [開局資料](../../game/data/campaigns/208-10.json) · [第五檔現貨驗證](../verification/map-567/README.md#向其他勢力購牛)

固定 Map 5.67 提交 `f15212fd4f23ad7cac6bbe4e4f2215805873498f`，208 年十月全域開局，劉備視角，種子 2026。三座收貨城各有 8 屯份牛力，各缺 2 份。分別替每座城試算採購，沒有下單。每列都是獨立備選，不同買家不能同時取得同一份餘額。

**已核對的遊戲資料。** 產地可售量、買賣關係、路段方向和長度、橋渡和轉運日、河段流速、現行買方路權、城區乾地共邊。江夏與廬江、長沙即使有直達陸路，乾地共邊仍是 0。長沙往江夏的水路受曹操所領南郡管制，同一賣家有陸路報價也不能據此認定水路可通。

**設計假設。** 每次買兩單位，十月一日出發，適運、有艙位、沿程無新增事故。按[試算公式](README.md#試算用價格)加運雜，海速每天 70 公里。以第一段陸路有乾地共邊的 D、F 假設已設互市，貨仍從產地出發。其餘不減免驗關。只模擬一處跨國驗關，沒有增設第三國商旅協定。預估只測去程，運力返程另外占用。農具、絹帛借用相同路線與外交條件比較運法，未核定這些城實際有貨。售價、互市、運費與時限都沒有寫入遊戲。

|編號|方向與運法|陸／河／海公里|計時補充|牛貨款＋運雜|天／可用旬數|
|---|---|---|---|---:|---:|
|A|廬江 → 江夏，陸運|297.3／0／0|橋渡 1 日|30＋7|23／3|
|B|長沙 → 江夏，陸運|335.7／0／0|橋渡 1 日|36＋8|26／3|
|C|長沙 → 江夏，水運|41／385.8／0|南郡未准通行|不接單|未定|
|D|長沙 → 武陵，陸路互市|164.5／0／0|共邊 18 格邊，橋渡 2 日|36＋4|14／2|
|E|長沙 → 武陵，水運|13.2／264.3／0|順 120.6 公里，逆 143.7 公里，轉裝 2 日|36＋6|16／2|
|F|夫餘 → 玄菟 → 遼東，互市轉內河|381.2／203／0|共邊 41 格邊，橋渡 1 日，順 140.3 公里，逆 62.7 公里，轉裝 2 日|30＋12|37／4|
|G|遼西 → 遼東，海運|76.2／62.7／384.1|港內河段 4 日，轉裝 3 日|36＋8|20／2|
|H|交趾 → 遼東，海運|118.3／62.7／4429.9|港內河段 4 日，轉裝 3 日|36＋33|81／9|

**怎樣選。** 夫餘比遼西省 2 金，晚兩旬可用。若早兩旬的新增官收值超過 2 金且資金充足，遼西更合算。武陵的兩批農具走水路比陸路早 1 日，兩者都在第二個旬界可用，多付 3 金沒有提早投產的效果。自動採購因此先比能否趕上結算，再比到岸價。商隊實際抵達日與玩家可用日期分列。

## 復算

在相同版本的專案根目錄，採用專案 Python 環境執行以下命令。腳本從遊戲開局讀出每段資料，用有理數計算至最後才取整。設計階段只檢驗靜態報價及方向，未推進戰役。八列中七列可算，C 依預期受阻，無缺樣。

```sh
sed -n '/^```python$/,/^```$/p' docs/production-trade/routes-208.md | sed '1d;$d' | PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source python3 -
```

每列依次為耕牛、農具、絹帛，每組四數依次為運雜金、到岸總金、日數、可用旬數。

```text
A 7/37/23/3 10/30/28/3 4/54/17/2
B 8/44/26/3 12/36/31/4 5/65/19/2
C closed
D 4/40/14/2 5/29/17/2 2/62/11/2
E 6/42/16/2 8/32/16/2 5/65/16/2
F 12/42/37/4 17/37/43/5 7/57/29/3
G 8/44/20/2 10/34/21/3 6/66/18/2
H 33/69/81/9 48/72/83/9 18/78/78/8
```

SHA-256 使用 UTF-8 與 LF，含文末換行。最後兩項分別為下列 Python 區塊和上列標準輸出，不含圍欄。

```text
4d505db67a337e841f2f1b206fcd5ba339f7f33ab9b41ef2ccff70463f54af62  game/map-survey.js
bc40941af0886a50cd0ac90e5064eb68bc4bf35bc5fa489b365c6cf6dd139b06  game/data/campaigns/208-10.json
5adcec18160141c042c30aa5383f24784b1e12da49c1876e7912de9ca1f04a6f  docs/verification/map-567/rules.json
379e250ba358c918298cf5cb057e587d85c1070645b4ea440ee9638c975b80d6  replay.py
ee9d6f94ae6272d6d766135faedb167ff75b5d3e5c15b9d5c8326abd09f532ac  quote.txt
```

```python
import json
from fractions import Fraction as F
from math import ceil
from pathlib import Path
from remake.session import CampaignSession
from remake import agriculture as ag, cattle_market as cm, route_network

rules = json.loads(Path('docs/verification/map-567/rules.json').read_text())
session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
session.command('new', dict(rules, faction='shu', seed=2026, full_world=True, agriculture=5), 0)
g, s = session.game, session.game.state
edges = {r['id']: r for r in g._known_routes(s)}
speeds = g.catalog.data['travel_rules']['river_speeds']
atlas = json.loads(Path('game/map-survey.js').read_text().split('=', 1)[1].strip().rstrip(';'))
date = atlas['dates']['20810']
def cells(runs):
    return {i for a, b in runs for i in range(a, b)}
wet = cells(atlas['wet'])
def dry(key):
    return cells(atlas['shapes'][date[key]][2]) - wet
def border(a, b):
    target = dry(b)
    return sum(p + d in target and (abs(d) > 1 or p // 1092 == (p + d) // 1092)
               for p in dry(a) for d in (-1092, -1, 1, 1092))

cases = [
    ('lujiang', 'jiangxia:lujiang:land'),
    ('changsha', 'jiangxia:changsha:land'),
    ('changsha', 'jiangxia:changsha:river'),
    ('changsha', 'changsha:wuling:land'),
    ('changsha', 'wuling:changsha:river'),
    ('buyeo', 'buyeo:xuantu:land', 'xuantu:liaodong:river'),
    ('liaoxi', 'liaoxi:liaodong:sea'),
    ('jiaozhi', 'liaodong:jiaozhi:sea'),
]
products = [(15, F(1), 18, 15), (12, F('1.5'), 12, 10), (22, F('0.5'), 30, 25)]
def evaluate(a, *ids):
    start = a
    land = river = sea = water_days = F(0)
    handling = bookings = common = 0
    for i, key in enumerate(ids):
        r = edges[key]
        b, = g._directional_neighbors([r], {})[a]
        if i == 0:
            common = border(a, b)
        land += F(str(r['land_km']))
        river += F(str(r.get('river_km', 0)))
        sea += F(str(r['sea_km']))
        handling += r['bridge_days'] + r['transfer_days']
        bookings += r['mode'] != 'land'
        if r['mode'] == 'sea':
            water_days += r['inland_days'][int(a == r['to'])]
        for seg in r.get('river_segments', []):
            direction = 'downstream' if seg['downstream_from'] == a else 'upstream'
            speed = speeds[seg['speed_key']][direction]
            water_days += F(str(seg['distance_km'])) / F(str(speed))
        a = b
    city = s.cities[a]
    bid, = [o for o in cm.offers(g, s, city) if o['source'] == start]
    assert bid['limit'] >= 2 and bid['terms'] in ('normal', 'friendly')
    assert ag.oxen(g, s, city)['total'] == 8 and cm.demand(g, s, city) == 2
    friendly = bid['terms'] == 'friendly'
    assert bid['unit'] - 2 * (bid['hops'] - 1) == (15 if friendly else 18)
    market = common > 0 and edges[ids[0]]['mode'] == 'land'
    if set(ids) & route_network.denied(g, s, city.owner):
        assert ids == ('jiangxia:changsha:river',)
        assert 'nanjun' in g.catalog.data['transit_control'][ids[0]]
        assert s.cities['nanjun'].owner == 'wei'
        return 'closed'
    results = []
    for speed, weight, normal, discount in products:
        days = ceil(land/speed + water_days + sea/70 + handling + (1 if market else 2))
        fee = ceil(2 * weight * (land/100 + river/200 + sea*3/1000))
        fee += 2 * bookings + int(not market)
        total = 2 * (discount if friendly else normal) + fee
        results.append(f'{fee}/{total}/{days}/{ceil(days/10)}')
    return ' '.join(results)

with ag.reading_duty(g, s):
    for label, case in zip('ABCDEFGH', cases):
        print(label, evaluate(*case))
```

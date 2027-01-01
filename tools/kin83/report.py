"""Recompute acceptance statistics from raw per-frame observations."""
import csv
import json
import math
import sys
from pathlib import Path
from statistics import median

root = Path("build/kin83")
out = Path("docs/verification/kin83")
clients = {"chromium": "Chromium 1728×900 @1.5", "4k": "Chromium 1920×1080 @2",
           "touch": "Chromium 390×844 @3 觸控", "large": "Chromium 430×932 @3 觸控",
           "webkit": "WebKit 1728×900 @1.5"}
arms = ("old", "new")
file = out/"browser.json"
if "--collect" in sys.argv:
    keys = [f"{a}-{c}" for c in clients for a in arms]
    keys += [f"fault-{a}-{c}" for c in ("chromium","touch") for a in arms]
    keys += ["ui-chromium", "ui-webkit"]
    data = {k: json.loads((root/f"{k}.json").read_text()) for k in keys}
    for k in ("build0","prebuild","build1","build2"):
        if k in ("prebuild","build2") and not (root/f"{k}.log").exists():
            continue
        data[k] = json.loads((root/f"{k}.log").read_text())
        del data[k]["output"]
    file.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')

data = json.loads(file.read_text())
checksum = 'ab472f5d460be12b66d57c3a45b4d8fc185067638950c2debfecd21bf21bd767'
lines = ['# 黃巾全域第 34 旬的縮放與拖動','',
         '每格為對照 → 修正版，時間單位為毫秒。每組分別採集三輪輸入期間的相鄰動畫幀間隔，合併後取中位數及第 95 百分位。穩定檢查值為各輪縮放後中位數，含至少 250 毫秒的觀察窗。','',
         '| 瀏覽器、CSS 視口與 DPR | 採樣幀 | 拖動 P50 | 縮放 P50 | 縮放 P95 | 縮放穩定檢查 |',
         '| --- | ---: | ---: | ---: | ---: | ---: |']
frames = 0
for client, title in clients.items():
    stats = []
    for arm in arms:
        d = data[f'{arm}-{client}']
        assert not d['errors'] and d['initial']['turn']==34
        assert d['initial']['checksum']==d['end']['checksum']==checksum
        assert not any(f[3] or f[4] or not f[6] for f in d['frames'])
        if arm=='new':
            frames += len(d['frames'])
        drag,zoom = ([r for r in d['runs'] if r['mode']==m] for m in ('drag','zoom'))
        assert len(drag)==len(zoom)==3 and all(r['settled'][1]>=5 for r in drag+zoom)
        samples = sorted(v for r in zoom for v in r['samples'])
        stats.append([len(d['frames']),median(v for r in drag for v in r['samples']),
                      median(samples),samples[math.ceil(len(samples)*.95)-1],median(r['settled'][0] for r in zoom)])
    lines.append('| '+title+' | '+' | '.join(f'{a:g} → {b:g}' for a,b in zip(*stats))+' |')
    for j in (1,2,4):
        if stats[1][j]>1.15*stats[0][j]:
            print("Review",client,j)
lines+=['',f'修正版合計 {frames} 幀。總覽圖未就緒、已呈現地形覆蓋不足、無地形卻隱藏底圖、未捕獲頁面錯誤均為零。兩組皆使用同一存檔且往返校驗一致。','',
        '另外注入一次向右偏移 4096 單位的回包、一次缺少末層的回包，以及一次切換鏡頭後才送達的回包。每次觀察 1350 毫秒。','']
for c in ('chromium','touch'):
    a,b = [data[f'fault-{arm}-{c}'] for arm in arms]
    assert a['offset']['bad']>0 and not a['errors'] and not b['errors']
    assert a['checksum']==b['checksum']==checksum
    for k in ('offset','incomplete','delayed'):
        assert not b[k]['bad'] and b[k]['final'][0]>1 and b[k]['final'][1]==0
    lines.append(f"- {clients[c]} 的故意錯位幀從 {a['offset']['bad']} 降至 0。缺層和晚到的測試最終均恢復有效圖層。")
for c in ('chromium','webkit'):
    d = data['ui-'+c]
    assert not d['errors'] and d['mother'][0]=='仇' and len(d['plates'])==6
    assert all(p[2]=='rgb(231, 209, 165)' and not p[3] for p in d['plates'])
(out/'performance.md').write_text('\n'.join(lines)+'\n')
rows = list(csv.DictReader((out/'openings.csv').open()))
assert len(rows)==len({(r['start'],r['world'],r['person']) for r in rows})==360
assert len({r['roundtrip'] for r in rows})==60
for r in rows:
    year = int(r['start'].split('-')[0])
    name = r['person'][0]
    active = int(r['debut'])<=year<int(r['death'].strip('?'))
    assert active==(r['status'] not in ('future','past'))
    if active:
        assert r['faction']==dict(仇='wei',劉='han',蔡='wei',董='',周='wu',袁='yuan_shu' if year<199 else 'wu')[name],r
    match = dict(劉=(174,188,521),仇=(206,226,526),袁=(201,252,553),周=(225,241,570)).get(name)
    spouse = f'san14-candidate-{match[2]:04d}' if match and match[0]<=year<match[1] else ''
    assert r['spouse']==spouse,(r,spouse)
print(len(rows),'records verified,',frames,'candidate frames')

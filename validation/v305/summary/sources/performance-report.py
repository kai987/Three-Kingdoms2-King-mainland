"""Render the measured V305 CPU and browser evidence for the archive."""
from argparse import ArgumentParser
import csv
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def main(raw, output):
    with (raw/'performance/performance-summary.csv').open(encoding='utf-8',newline='') as stream:
        rows=list(csv.DictReader(stream))
    status=read(raw/'performance/performance-status.json')
    plan=read(raw/'performance/plan.json')
    browser=read(raw/'technical/browser-worker-perf.json')
    setup=plan['settings']
    groups=('B0','B1','B2')
    index={(r['probe'],r['group']):r for r in rows}
    lines=['# V305 實際規劃性能', '',
        f"同機 {plan['source']['host']['cpu']}，原生 Rust 後端。每個探針按 B0、B1、B2 對照，各 10 次獨立進程，每次熱身一旬後測 3 旬。共 {sum(int(r['samples']) for r in rows)} 個計時旬。受控熱點的每一次正式計時都經原本的觀戰命令與戰略 AI。", '',
        '| 探針 | B0 P95 秒 | B1 P95 秒 | B2 P95 秒 | B2 相對 B0 | 各臂最高 RSS MiB |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name in setup['fixed']+setup['active']:
        a,b,c=(index[name,group] for group in groups)
        peak=max(float(r['max_peak_mib']) for r in (a,b,c))
        lines.append(f"| {name} | {float(a['p95_cpu']):.3f} | {float(b['p95_cpu']):.3f} | {float(c['p95_cpu']):.3f} | {float(c['rel_p95_pct']):+.1f}% | {peak:.1f} |")
    legal=index['legal_dispatch','B2']
    shared=index['shared_resource','B2']
    lines+=['',f"合法派遣探針累計搜尋 {legal['route_searches']} 次，計算 {legal['candidates']} 名押運候選，實際下令 {legal['road_order']} 次。共用資源探針實際下令 {shared['road_order']} 次。無餘糧和同旬已有發運的探針均從實際城市帳與運位重新估算。", '']
    if status['relative_warnings']:
        lines.append('P95 相對增幅超過 30% 的探針 '+ '、'.join(
            f"{r['probe']} {r['group']}（{r['delta']:+.1f}%）" for r in status['relative_warnings'])+'。')
    else:
        lines.append('相對 P95 警戒項為零。')
    lines+=['絕對耗時與記憶體門檻'+('通過。' if status['absolute'] else '有超限項。')+
            '原始計時、牆鐘、P50、P95、最大值及序列化單列。', '',
            '[逐探針 CSV](../data/performance-summary.csv) · [測量設定](../checks/performance-plan.json)', '',
            '## 完整導出的開銷', '',
            '| 模式 | 採集開啟平均 CPU 秒 | 採集關閉平均 CPU 秒 | 流水 flush 牆鐘秒 |',
            '| --- | ---: | ---: | ---: |']
    for group in groups:
        name=f'{group}-208-10-2026-211'
        a=read(raw/'preflight'/name/'identity.json')
        b=read(raw/'unobserved'/name/'identity.json')
        means=[sum(s['cpu'] for s in r['cpu_turns'])/len(r['cpu_turns']) for r in (a,b)]
        lines.append(f"| {group} | {means[0]:.3f} | {means[1]:.3f} | {a['flush_wall']:.3f} |")
    lines+=['','完整導出的三旬同輸入預檢檢查了相同命令結果、領域狀態和 RNG。這組短樣本提供觀察成本的參考。正式自然矩陣逐旬 CPU 與寫出邊界留在各局資訊。', '',
            '## 瀏覽器 Worker', '',
            f"Chromium {browser['chromium']}。從已載入的受控戰役按真實觀戰控制推進兩旬，再向 Worker 請求緊湊存檔。", '',
            '| 視口 | 換旬至畫面完成秒 | 緊湊存檔 bytes |',
            '| --- | --- | ---: |']
    for row in browser['measurements']:
        dim=row['viewport']
        times='、'.join(f'{x/1000:.2f}' for x in row['turnAndRenderMs'])
        lines.append(f"| {dim['width']}×{dim['height']} | {times} | {row['saveBytes']:,} |")
    lines+=['','Worker 內實際執行 Python／Pyodide 和 WASM。表中時間含使用者操作與渲染，頁面堆引用 Chromium CDP 報值。觸控為 Chromium 模擬。','',
            '[瀏覽器原數](../checks/browser-worker-perf.json)']
    output.write_text('\n'.join(lines)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    main(args.raw,args.output)

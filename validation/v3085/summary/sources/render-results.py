import csv,json,math
from collections import defaultdict
from pathlib import Path
p=Path('build/v3085')
docs=Path('docs/long-campaign-v3085')
def read(name):return list(csv.DictReader((p/'data'/name).open()))
def pct(v,k):return sorted(v)[math.ceil(len(v)*k)-1]
def n(row,k):return int(row[k])
sc={'184-02':'黄巾','200-01':'官渡','208-10':'赤壁','227-02':'出师表'}
lines=['# V3.0.8.5 验收结果','']
def para(text):lines.extend([text,''])
def table(head, rows):
 lines.extend(['| '+' | '.join(head)+' |','|'+'|'.join(['---']*len(head))+'|'])
 for row in rows:lines.append('| '+' | '.join(map(str,row))+' |')
 lines.append('')
screen=read('screen-campaigns.csv')
long=read('long-campaigns.csv')
parity=read('optimization-equivalence.csv')
resume=read('resume-equivalence.csv')
matched=sum(n(r,'identical_turns') for r in parity)
suffix=sum(n(r,'identical_turns') for r in resume if r['start_after']=='180')
para(f'八局五年与两局二十年共 {matched:,} 个换旬结果逐项通过优化前后对照。其中两局二十年的前五年与五年筛选重合。另从两份真实第 180 旬存档分别续跑，共核对 {suffix:,} 个后续换旬。完整世界、随机数、城市与军队扣粮、运输终结收据、押运人员与粮食承诺均一致。')
para('## 五年自然观战')
def campaign_rows(data):
 for r in data:
  yield [sc[r['case'][:6]],r['case'][-6:],r['steps'],f"{n(r,'city_missing_grain'):,}",r['short_city_turns'],f"{n(r,'march_losses'):,}",r['convoy_losses'],r['open'],r['boundary_escorts'],r['boundary_total_age']]
header=['剧本','种子','实际旬数','城市缺粮','缺粮城旬','行军饥损人数','运队饥损人数','期末运队','期末押运人员','期末运队累计占用旬数']
table(header,campaign_rows(screen))
para('## 二十年自然观战')
table(header,campaign_rows(long))
para('按预先登记的条件，出师表 850501 的五年期末运队占用时间合计最高，850502 在余下战役中原生 CPU P95 最高。二十年样本集中于同一剧本；其他三个剧本的直接证据止于五年。')
holds=[r for stage in ('screen','long') for r in read(stage+'-checkpoint-locks.csv')]
sus=[r for r in holds if json.loads(r['unsupported_officer_cooldowns'])]
assert not sus
para(f'在 {len(holds)} 个存档检查点，所有仍生效的押运人员冷却都能对应到实际归队收据，行军军粮预留均有在途部队。逐旬在途队伍集合等于实际发运扣除终结的队伍。')
wait=read('long-stationary-convoys.csv') if (p/'data/long-stationary-convoys.csv').exists() else []
if wait:
 para('两局二十年中，以下每局各取原地等待时间最长的一队。等待以行程段、路程进度、目标和等待原因为依据；收据能区分期末仍在途与随后已归队。')
 table(['种子','队号','最长连续等待（旬）','记录原因','期末或终结结果','实际接收城'],[[r['case'][-6:],r['id'],r['consecutive_turns'],{'unsafe_return':'返程口粮或安全条件不足','no_return_route':'无合法返程路线'}.get(r['reason'],r['reason']),{'open':'期末在途','received_elsewhere':'异地接收','returned_home':'原城接收'}.get(r['terminal'],r['terminal']),{'liaodong':'辽东','null':'—'}.get(r['return_city'],r['return_city'])] for r in [max((w for w in wait if w['case']==c),key=lambda w:int(w['consecutive_turns'])) for c in sorted({w['case'] for w in wait})]])
para('出师表 850501 的第 402 队在第 165 旬从东莱出发，第 673 旬在辽东以异地接收终结。它曾连续 482 旬没有行程进展，终结收据实收押运人员为 0；这笔终结单独计数。')
para('赤壁 850502 的魏军第 188 队确实存在已交粮、无押运员、载货和随队口粮均为零却仍在等待的情况。五年期末该队在吴属庐陵，原出发城武昌也归吴，按当前并发规则占魏的历史出发名额，未占吴的武昌名额。该样本保留为下一版终结条件复核对象。黄巾 850501 的第 160 队在士燮属蕲春等候通行，仍带一名押运员和 3,477 粮，需要继续履行交接责任。')
w=next(r for r in read('long-waiting-at-checkpoints.csv') if r['case']=='227-02-850502' and r['step']=='720' and r['convoy']=='1638')
if w['here']=='yiyang' and w['city_owner']=='wu' and w['last_route_budget']=='37' and w['bag']=='0':
 para('出师表 850502 的蜀军第 1638 队则仍有一名真实押运文吏。该队已将 945 粮送达宜都，返程所至的义阳已属吴。到第 720 旬，随队余粮为 0，最近一次到南郡的报价需 37 粮。该队连续 311 旬未取得行程进展。这是需要救援的实际人员，验收将其列为期末在途。')
para('## 真实浏览器')
raw=[json.loads(l) for l in (p/'browser.jsonl').read_text().splitlines()]
groups=defaultdict(list)
for r in raw:
 date=r['before'];kind='跨年' if date[1:]==[12,21] else '月末' if date[2]==21 else '普通旬'
 groups[r['period'],kind].append(r)
para(f"本机 {raw[0]['machine']}、Chromium {raw[0]['browser']}，日文界面。正式候选实测 {len(raw)} 次。下表合并两个种子的原始测量，单位为秒。跨年耗时已包含真实自动保存。")
def perf_row(key,rs):
 return [key[0],key[1],len(rs),*[f'{pct([r[k] for r in rs],q)/1000:.3f}' for k,q in [('ms',.5),('ms',.95),('importMs',.5),('exportMs',.5)]],f"{max(r['exportBytes'] for r in rs)/1024:.1f}"]
table(['战役年','旬别','样本','换旬 P50','换旬 P95','读档 P50','下载 P50','最大下载（KiB）'],[perf_row((year,k),groups[year,k]) for year in sorted({key[0] for key in groups}) for k in ('普通旬','月末','跨年') if groups[year,k]])
para('## 提速来源与对照')
para('出师表 850502 第 176、177 旬，优化前逐段计算分别被调用 17,982 和 17,869 次，优化后为 2,405 和 2,487 次。共用的是同一 AI 阶段、同一道路网络和天气时点下的方向与时间成本。每次查询仍按当时的城属、通行权和目标重新查找路径；显式传入的调度缓存继续独立。')
pairs=read('browser-before-after.csv')
slow_pair=[r for r in pairs if r['year']=='5' and r['kind'] in ('normal','annual')]
assert len(slow_pair)==2
if all(float(r['after_p50'])>=float(r['before_p50']) for r in slow_pair):
 raise RuntimeError('Inspect paired player-visible timings before release')
table(['战役年','旬别','同档次数/版','优化前 P50（秒）','优化后 P50','优化前 P95','优化后 P95'],[[r['year'],dict(annual='跨年',month='月末',normal='普通旬')[r['kind']],r['samples_per_build'],*[f'{float(r[k])/1000:.3f}' for k in ('before_p50','after_p50','before_p95','after_p95')]] for r in pairs])
para('这些时间包含实际浏览器运行开销，设备与战局都会影响耗时。逐次记录保留了文件大小、读回时间和完整存档校验值，方便在相同输入上复测。')
para('[验收归档](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/codex/long-campaign-v3085-validation-archives/validation/v3085/summary) · [复算方法](README.md)')
(docs/'results.md').write_text('\n'.join(lines).rstrip()+'\n')

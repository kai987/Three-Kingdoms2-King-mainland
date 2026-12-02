from pathlib import Path
import csv,json,sys,collections
data=Path(sys.argv[1]);result=Path(sys.argv[2]);stress=Path(sys.argv[3])
rs=list(csv.DictReader((data/'same-save-orders.csv').open()))
s=[json.loads(p.read_text()) for p in sorted(stress.glob('*/*.json'))]
assert len(s)==14
with (data/'protected-stress.csv').open('w') as f:
 fields=[k for k in s[0] if k!='forced_wait']
 w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore',lineterminator='\n');w.writeheader();w.writerows(s)
m=json.loads((data/'totals.json').read_text());a,b=m['0'],m['3083']
def cnt(rows,fn):return sum(1 for r in rows if fn(r))
def change(k):return b[k]-a[k]
out=['# V3.0.8.3 按期追加调粮的验收结果','','**实验已实现，保留默认关闭。** 20 局独立三年观战中，开启后全图城市缺粮和押运支出下降，但行军饥损增加。五个剧本、两个新种子的结果不支持把等待策略用于全部新战役。','','## 独立自然观战','','| 指标（每臂 10 局） | 原规则 | 等一旬再报价 | 差值 |','|---|---:|---:|---:|']
for label,k in [('首次决定延期','deferrals'),('城市应付粮','due'),('城市实付粮','paid'),('城市缺口','missing'),('缺粮城旬','shortage_turns'),('行军饥损（人）','march_hunger_losses'),('运队饥损（人）','convoy_hunger_losses'),('普通运队耗粮','convoy_rations'),('押运人日','convoy_rationed_person_days'),('城市调粮命令书','city_grain_security_books'),('普通运队发运书令','convoy_books'),('观察结束时尚在途的普通运队','convoy_open')]:
 out.append(f"| {label} | {a[k]:,} | {b[k]:,} | {change(k):+,} |")
out+=['','发运书令与城市调粮书令有重叠。实际供餐、人口和兵力的变化会共同影响收支。行军饥损是整个配对战局的差异，不能把每名损失都直接归到某一笔等待决定。','','| 开局 | 种子 | 城市缺口变化 | 行军饥损变化 | 押运人日变化 |','|---|---:|---:|---:|---:|']
for r in csv.DictReader((data/'paired-effects.csv').open()):
 out.append('| '+r['scenario']+' | '+r['seed']+' | '+' | '.join(f'{int(r[k]):+,}' for k in ('missing','march_hunger_losses','convoy_rationed_person_days'))+' |')
out+=['','## 同一存档、同一报价','','候选在原单被选中的瞬间才对该次需粮启用。记录随后实际付款、供餐、归队以及截止日仍在途的订单。原规则回放在旧档覆盖的日期逐旬核对领域哈希。','','| 样本 | 笔数 | 原报价可等 | 后续同次需粮曾延期 | 目标城累计缺口变少／相同／变多 |','|---|---:|---:|---:|---:|']
for name,label in [('duplicate','原来确认的追加订单'),('protected','后单实收用于供餐')]:
 subset=[r for r in rs if r['sample']==name]; diffs=[int(r['target_gap_delta']) for r in subset]
 out.append(f"| {label} | {len(subset)} | {cnt(subset,lambda r:r['eligible_at_original_quote']=='True')} | {cnt(subset,lambda r:int(r['deferral_count'])>0)} | {sum(v<0 for v in diffs)}／{diffs.count(0)}／{sum(v>0 for v in diffs)} |")
comparable=[r for r in s if r['forced_wait_gap'] is not None and r['control_gap'] is not None]
worse=[r for r in comparable if r['forced_wait_gap']>r['control_gap']]
out+=['',f"保护样本的原始收支显示，这 14 笔实收入仓后，若保持其他交易、移除该笔入库，至少有一餐会少粮。直接强制原单延一旬、允许后续 AI 重新调拨时，{len(comparable)} 笔的原餐次可比，{len(worse)} 笔在该餐产生更大缺口。两种证据分别描述历史粮食用途和实际可替代性。",'','正式默认配置为 AI 212、同旬双发、30412 调度、3043 河埠和 3075 关闭。实验版本 3083 可在新战役界面手动选择，原存档按已有设置恢复。完整逐局、逐单记录和复算方法见归档。']
result.write_text('\n'.join(out)+'\n')

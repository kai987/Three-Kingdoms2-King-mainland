"""Rebuild the offline, annotated campaign concordance from game rules and our reading notes."""
from collections import Counter
import csv
from pathlib import Path
import json
import re
import subprocess

from remake import events, historical_campaigns as h, historical_chapters, historical_disasters, history_arc as arc
from remake import southern_mission as south, three_visits as visits

here = Path(__file__).parent
out = Path('docs')
base = '970064da828e7c3bc420bb75e264bea35302add3'
repo = 'https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/'+base+'/'
receipts = json.loads((out/'verification/map-503/starts.json').read_text())
js = Path('game/events.js').read_text()
covers = Path('game/loading-cover.js').read_text()
embassy = json.loads(subprocess.check_output(['node','-e',"""
require('./game/map-history.js'); console.log(JSON.stringify(GameMapHistory.embassy))
"""]))
books = {'S': ('三國志',2), 'T': ('資治通鑑',3), 'J': ('晉書',3), 'H': ('後漢書',2)}
sources = {}


def book(key):
    family, number = key[0], int(key[1:])
    name, width = books[family]
    key = family+str(number)
    sources[key] = [name+' 卷'+str(number),f'https://zh.wikisource.org/wiki/{name}/卷{number:0{width}}']
    return key


def stamp(date):
    return date[0]*12+date[1]-1


def month(n):
    return f'{n//12}年{n%12+1}月'


def period(a,b):
    if a == b:
        return month(a)
    return month(a)+'至'+(month(b) if a//12 != b//12 else str(b%12+1)+'月')


def event_title(k):
    if k in arc.STORIES:
        return arc.STORIES[k].title[0]
    if k in embassy:
        return embassy[k]['title'][0]
    if k.startswith('historical_canal_'):
        return historical_chapters.CHAPTERS[k].note.split('。')[0]
    return re.search(r'\b'+k+r""":\s*(?:\{\s*title:\s*)?\[["']([^"']+)""",js)[1]


def code(module,token):
    path = 'source/remake/'+module+'.py'
    lines = Path(path).read_text().splitlines()
    assert any(token in v for v in lines),(module,token)
    line = next(i for i,v in enumerate(lines,1) if token in v)
    return repo+path+'#L'+str(line)


scenarios = []
for group in ('campaigns','supplements'):
    for path in json.loads(Path(f'game/data/{group}/index.json').read_text())['catalogs']:
        d = json.loads(Path('game/data',path).read_text())
        item = d['main_scenario']
        if item.get('fictional'):
            continue
        y = d['start_year']
        opening = d['id']
        paintings = re.findall(r"\['"+opening+r"',(?:\[|'[^']+',)'\d+-\d+[ab]?','([^']+)'",covers)
        scenarios.append(dict(id=opening,year=y,name=item['title'],start=stamp((y,d['start_month'])),
                              art=paintings,seen=[event_title(k) for k in receipts[opening]],
                              rows=[],rules=[],file=repo+'game/data/'+path))
scenarios.sort(key=lambda s:s['start'])
index = {s['year']:s for s in scenarios}
assert len(index) == len(scenarios) == 24
for i,s in enumerate(scenarios):
    end = scenarios[i+1]['start']-1 if i+1<len(scenarios) else stamp((280,12))
    s.update(end=end,period=period(s['start'],end))

for row in (here/'history.txt').read_text().splitlines():
    if not row or row.startswith('#'):
        continue
    year,time,title,status,detail,refs = row.split('|')
    index[int(year)]['rows'].append([time,title,status,detail,[book(v) for v in refs.split()]])

rules = {}
def put(key,category,window,link,note='',date=None,source='',title=None):
    a,b = map(stamp,window)
    assert key not in rules
    rules[key] = dict(key=key,type=category,title=title or event_title(key),since=a,until=b,
                      date=date or period(a,b),url=link,note=note,ref=source)


for k,(a,b,*_) in h.RULES.items():
    chapter = k in historical_chapters.CHAPTERS
    cat = '运河' if 'canal_' in k else '战役'
    note = ''
    if k == south.WU_FUNAN:
        cat,note = '旧档','保留验证旧纪事，新局在实际启航时记一条出使消息。'
    if k == h.SOUTH:
        note = '须有孙刘结盟记录，曹军以南郡为据点。实际行军仍受军令、兵粮与道路限制。'
    if k == h.XIANG_BOUNDARY:
        note = '排除首回合，查双方据有的六郡。'
    module = 'historical_chapters' if chapter else 'historical_campaigns'
    token = repr(k.removeprefix('historical_canal_')) if cat=='运河' else k
    put(k,cat,(a,b),code('canals' if cat=='运河' else module,token),note)

for k,story in arc.STORIES.items():
    start,end = story.start,story.start+story.months-1
    previous = arc.EXISTING.get(story.key)
    if story.key in arc.PARENTS:
        previous = arc.kind(arc.PARENTS[story.key])
    condition = ('须先有「'+event_title(previous)+'」'+('的史实分支。' if previous in arc.STORIES else '的记录。')) if previous else ''
    if story.key == 'longzhong':
        condition += '须完成第三访，且仍在第三访当月。'
    if story.key in ('huang','fire'):
        condition += '吴据柴桑，曹据南郡。周瑜、黄盖在吴，曹操为曹方君主。'
    if story.key == 'fire':
        condition += '魏方决定是否解除船阵。'
    put(k,'抉择',((start//12,start%12+1),(end//12,end%12+1)),code('history_stories',story.key+'|'),
        condition,source=book(story.source))

for k,(parent,window,*_) in h.BATTLE_STAGES.items():
    put(k,'接战',window,code('historical_campaigns',k.removeprefix('historical_').upper()+': ('),'先有「'+event_title(parent)+'」，还要实际接战且指定人物参战。')
put(h.ALLIANCE_ENDED,'外交',(h.JINGZHOU_RUPTURE,h.RULES[h.YILING][1]),
    code('historical_campaigns','if JINGZHOU_RUPTURE'),'原盟约仍有效且满足荆州战线或夷陵开战等条件。')
for k in visits.STAGES:
    put(k,'三顾',(visits.START,visits.END),code('three_visits',k),'徐庶举荐后由刘备方逐次登门，需满足人物和行动条件。')
for step in ('uprising','first_mission','liu_pi_joins','cao_ren','second_mission','gong_du_joins',
             'cai_yang_defeated','cao_expedition','liu_biao_refuge'):
    k = 'historical_runan_'+step
    put(k,'汝南',((200,7),(201,12)),code('runan_campaign',k),'官渡剧本专属。后续按派遣、接战与战果推进，非固定日。',date='200年7月起 · 分阶段')
for k in south.EVENTS:
    departure = k==south.DEPARTED
    put(k,'南海',(south.DEPARTURE_DATE,south.RETURN_DATE),code('southern_mission','STOPS =' if k in embassy else k),
        '游戏推演，不能当作使团逐站到访的史证。'+('另兼容 244 年的旧安排。' if departure else ''),
        '227年2月起 · 可启航' if departure else '随船期与行动')
assert set(rules)==set(events.MILESTONE_KINDS),sorted(set(rules)^set(events.MILESTONE_KINDS))
n_milestones=len(rules)
for k,e in historical_disasters.EPISODES.items():
    date = (e.year,e.month)
    put('disaster_chronicle/'+k,'灾害',(date,date),code('historical_disasters',k+"': Episode"),
        '纪事起月，后续影响与持续时间另判。',title=e.title)
early=json.loads(Path('game/data/campaigns/184-02.json').read_text())
for field,titles in [('faction_foundings',['凉州起兵','宋建起事']),('faction_coups',['韩遂夺权'])]:
    for event,title in zip(early[field],titles,strict=True):
        put(event['id'],'地方',(event['date'],event['date']),code('dated_events',field),'184 开局专有配置，月份含玩法设定。',title=title)
# Stable source order puts parents before their children in the same month.
def order(r):
    return (r['since'],r['key']==arc.kind('longzhong'))


for s in scenarios:
    s['rules'] = sorted((r for r in rules.values() if r['since'] <= s['end'] and r['until'] >= s['start']),
                        key=order)
    assert s['rules'] and s['rows']
assert {r['key'] for s in scenarios for r in s['rules']}==rules.keys()
assert len(index[208]['art'])==4
assert sum(len(s['rows']) for s in scenarios)==90
assert [r['key'] for r in index[208]['rules'] if r['type']!='灾害']==[
    h.ALLIANCE,h.SOUTH,arc.kind('huang'),arc.kind('fire'),h.MARRIAGE]
assert dict(receipts['record'])[arc.kind('fire')]=='record'
assert arc.kind('fire') not in dict(receipts['diverge'])
payload=dict(scenarios=scenarios,refs=sources,total=n_milestones,base=repo)
with (out/'history-rules.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['游戏事件','分类','游戏时间或顺序','相交时段（非剧本准入白名单）','条件摘记','规则索引','实装依据','抉择所引卷次'])
    for r in sorted(rules.values(),key=order):
        openings='、'.join(s['name'] for s in scenarios if r in s['rules'])
        writer.writerow([r['title'],r['type'],r['date'],openings,r['note'],r['key'],r['url'],sources.get(r['ref'],['',''])[1]])
print('scenarios',len(scenarios),'milestones',n_milestones,'indexed',len(rules),'illustrations',sum(len(s['art']) for s in scenarios))
print(Counter(row[2] for s in scenarios for row in s['rows']))
print(Counter(r['type'] for r in rules.values()))
template = (here/'report.html').read_text()
(out/'history-events.html').write_text(template.replace('/*REPORT_DATA*/',json.dumps(payload,ensure_ascii=False,indent=1)))

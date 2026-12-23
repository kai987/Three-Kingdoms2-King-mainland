"""Independent port service table by actual opening, excluding unreleased works."""
from common import *
import csv,sys
from collections import defaultdict
survey=read(D/'national.json')
table=csv.writer(sys.stdout,delimiter='\t',lineterminator='\n')
table.writerow(['剧本','年月','启用城','城际段','接港路','在册海运或探索港','已通工程','不依赖拟接渠可达海港','需拟接渠','须转陆路'])
for e in survey['epochs']:
    date=divmod(e['date'],100)
    live={k for k,v in survey['canals'].items() if tuple(v['opens'])<=date}
    def active(v):
        return (not v.get('dates') or live.intersection(v['dates'])) and (not v.get('event') or v['event'] in live)
    ports={k:v for k,v in survey['ports'].items() if v['id'] in e['active'] and active(v)}
    sea={k for k,v in ports.items() if {'sea','explore'}.intersection(v['modes'])}
    roads=[survey['roads'][i] for i in e['roads']]
    land=[r for r in roads if 'pier' not in r]
    access=[r for r in roads if r['dst'] in ports]
    assert set(e['active'])=={r['src'] for r in land+access}|{r['dst'] for r in land}
    assert set(ports)=={r['dst'] for r in access}
    edges={k:v['nodes'] for k,v in survey['paths'].items() if active(v) and v['kind']!='explore'}
    # Every whole lane is initially a component. At a same-point alias or
    # approved chart junction merge only the two open incident components.
    bynode=defaultdict(set)
    for k,pair in edges.items():
        for n in pair:bynode[n].add(k)
    def connected(proposals):
        adj={k:set().union(*(bynode[n] for n in pair)) for k,pair in edges.items()}
        for join in survey['joins']:
            x,y=join['edge'],join['host']
            if x in edges and y in edges and (not join['proposed'] or proposals):
                adj[x].add(y)
                adj[y].add(x)
        connected=set()
        todo=list(bynode[survey['ports']['bohai@992,184']['node']])
        while todo:
            k=todo.pop()
            if k not in connected:
                connected.add(k)
                todo.extend(adj[k]-connected)
        return {k for k,p in ports.items() if bynode[p['node']]&connected}
    direct,planned=connected(False),connected(True)
    assert sea<=direct<=planned
    table.writerow([e['title'],e['date'],len(e['active']),len(land),len(access),len(sea),len(live),len(direct),
                    ','.join(sorted(planned-direct)),','.join(sorted(ports.keys()-planned))])

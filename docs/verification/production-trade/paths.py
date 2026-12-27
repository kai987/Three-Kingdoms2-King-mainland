"""Published A-H samples, evaluated with the live commerce graph."""
from sample import start, cr, ag

cases = [
    ('lujiang', 'jiangxia', ['jiangxia:lujiang:land'], (7,37,23,3)),
    ('changsha', 'jiangxia', ['jiangxia:changsha:land'], (8,44,26,3)),
    ('changsha', 'jiangxia', ['jiangxia:changsha:river'], 'passage'),
    ('changsha', 'wuling', ['changsha:wuling:land'], (4,40,14,2)),
    ('changsha', 'wuling', ['wuling:changsha:river'], (6,42,16,2)),
    ('buyeo', 'liaodong', ['buyeo:xuantu:land','xuantu:liaodong:river'], (12,42,37,4)),
    ('liaoxi', 'liaodong', ['liaoxi:liaodong:sea'], (8,44,20,2)),
    ('jiaozhi', 'liaodong', ['liaodong:jiaozhi:sea'], (33,69,81,9)),
]

def replay(game):
    state = game.state
    with ag.reading_duty(game,state):
        for name,(source,target,ids,expected) in zip('ABCDEFGH',cases):
            buyer, seller = state.cities[target].owner,state.cities[source].owner
            graph = cr.network(game,state,buyer)
            blocked = next((graph.refusals[k] for k in ids if k in graph.refusals),None)
            if blocked:
                yield name,blocked,expected
                continue
            path = []
            at = source
            for key in ids:
                edge = graph.edges[at,key]
                path.append(edge)
                at = edge.target
            assert at==target and all(state.cities[e.target].owner in graph.transit for e in path)
            unit = cr.terms(state,buyer,seller,graph)[1]
            market = cr.shared(game,path[0])
            assert market==(name in 'DF')
            days,fee = cr.cost(path,2,market)
            yield name,(fee,fee+2*unit,days,(days+9)//10),expected

if __name__=='__main__':
    for name,actual,expected in replay(start().game):
        print(name,actual,expected)
        assert actual==expected

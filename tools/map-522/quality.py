"""Compare the source and crop resolution across two locked passes."""
from evaluate import *
first=records(d/'first/selection.jsonl')
first_art=records(d/'first/after.jsonl')
last=records(d/'selection.jsonl')
last_art=records(d/'after.jsonl')
u=read(d/'sheets.json')
detail={i:key for key,plan in u.items() if isinstance(plan['source'][0],str) for i in plan['ids']}
def check():
    assert len(detail)==18
    assert len(first)==len(first_art)==len(last)==len(last_art)==1224
    frames=[]
    for i,(a,f,z,m) in enumerate(zip(first,first_art,last,last_art)):
        assert a['id']==z['id'] and a['sha']==f['sha'] and z['sha']==m['sha']
        if i not in detail:
            assert a==z and f==m,i
        if z['key']=='old':continue
        code=detail.get(i)
        if code:
            src=u[code]['source'][u[code]['ids'].index(i)]
            assert src==a['key']
            assert z['key'] in [code,src]
        pixels=round(m['side']*z['frame'][2]/1000,2)
        assert pixels>=160 and m['side']>=f['side']
        frames.append(dict(num=i,name=a['name'],original=before[i]['side'],initial=f['side'],final=m['side'],crop=pixels,second=z['key']!=a['key']))
    assert len(frames)==180
    assert not read(d/'stats.json')['changedOver']
    print('New high-resolution art',sum(r['second'] for r in frames),'min crop span',min(r['crop'] for r in frames))
    print('Smaller than baseline',[(r['name'],r['original'],r['final']) for r in frames if r['original']>r['final']])
    dump(d/'resolution.json',frames)
if __name__=='__main__':check()

"""Live state to phase-scoped deltas. Returned values are diagnostic only."""
from array import array
from collections import Counter
from functools import wraps
import json
import sys
from time import perf_counter
from remake import city_economy, command_books, grain_market, logistics, military_budget
from remake import strategic_granary, transport_coordination as tc
from js import probeExchange, probeFormat


def officer_number(key):
    return key if isinstance(key,int) else 2000000+int(key.removeprefix('clerk-'))


class RecoveryProfile:
    def __init__(self):
        self.reset()
        original=tc._run_recovery
        @wraps(original)
        def phase(g,s,o,p):
            start=perf_counter()
            self.ids={key:i for i,key in enumerate(s.cities)}
            self.log=dict(owner=o,phase=p,id_map_ms=(perf_counter()-start)*1000,frames=[])
            self.previous={};self.rebuilt={};self.gen=0
            try:
                self.update(g,s,o,0,0)
                return original(g,s,o,p)
            finally:
                released=perf_counter()
                self.exchange([1,2,self.gen,0,0],{},'close')
                self.rows.append(self.log)
                self.log=None;self.previous={};self.rebuilt={};self.ids={}
                self.rows[-1]['cleanup_ms']=(perf_counter()-released)*1000
        tc._run_recovery=phase
        commit=tc._commit
        @wraps(commit)
        def paid(g,s,row):
            outcome=commit(g,s,row)
            if self.log is not None:
                self.gen+=1
                self.update(g,s,row.demand.owner,1,1 if outcome[0] else 2 if outcome[1] else 3)
            return outcome
        tc._commit=paid
    def reset(self):
        self.rows=[];self.log=None
    def update(self,g,s,o,op,receipt):
        start=perf_counter()
        rows={}
        absent=city_economy.absent_troops(g,s)
        cities={k:c for k,c in s.cities.items() if c.owner==o}
        books=command_books.remaining(s,o)
        for k,c in cities.items():
            i=self.ids[k];stock=grain_market.available(s,k,'buy')
            floor=logistics._pool(s)['cities'][k]['policy']['reserve_grain']
            rows[1,i]=(i,c.grain,c.gold,c.reserves,stock or 0,floor)
            for ident in c.roster.officer_ids:
                officer=s.officers[ident]
                rows[2,officer_number(ident)]=(i,officer.troops,int(officer.alive),int(officer.faction_id==o),int(ident in absent),0)
        convoys=[r for r in logistics._pool(s)['convoys'] if r['owner']==o]
        for r in convoys:
            source=self.ids[r['source']] if r['source'] in cities else -1
            target=self.ids[r['target']] if r['target'] in cities else -1
            journey=r['journeys'][-1]
            deliver=int(r['status']=='outbound' and not r['delivery_done'] and r['target_march'] is None and 'convoy_relief' not in r)
            rows[3,r['id']]=(source,target,r['cargo']['grain'],journey['supply']['remaining'],deliver,journey['arrival_turn'])
        holds=[r for r in strategic_granary.commitments(s) if r['owner']==o]
        for r in holds:rows[4,r['id']]=(self.ids[r['source']],r['load'],r['rations'],self.ids[r['target']],r['deadline'],0)
        projected=perf_counter()
        frame=[1,op,self.gen,books,receipt]
        for (kind,key),v in self.previous.items():
            if (kind,key) not in rows:frame.extend((-kind,key,0,0,0,0,0,0))
        for key,v in rows.items():
            if self.previous.get(key)!=v:frame.extend((*key,*v))
        changed=perf_counter()
        stats=dict(generation=self.gen,all_rows=len(rows),delta_rows=(len(frame)-5)//8,receipt=receipt,
                   projection_ms=(projected-start)*1000,delta_ms=(changed-projected)*1000)
        self.previous=rows
        out=self.exchange(frame,stats,'init' if op==0 else 'delta')
        assert out[:3]==[self.gen,books,len(rows)]
        apply_start=perf_counter()
        for pos in range(3,len(out),10):self.rebuilt[out[pos]]=tuple(out[pos+1:pos+10])
        stats['apply_ms']=(perf_counter()-apply_start)*1000
        stats['required_ms']=(perf_counter()-start)*1000
        if 'full_python' in globals():
            py_start=perf_counter();ref_books,result=full_python(g,s,o)
            stats['python_same_outputs_ms']=(perf_counter()-py_start)*1000
            assert ref_books==books and all(self.rebuilt[self.ids[k]]==v for k,v in result.items())
        # Independent reference; kept outside every interface timer. Check all cities, including unchanged ones.
        check=perf_counter()
        outgoing=Counter();incoming=Counter();reserved=Counter()
        for r in convoys:
            outgoing[r['source']]+=r['cargo']['grain']+r['journeys'][-1]['supply']['remaining']
            if r['status']=='outbound' and not r['delivery_done'] and r['target_march'] is None and 'convoy_relief' not in r:incoming[r['target']]+=r['cargo']['grain']
        for r in holds:reserved[r['source']]+=r['load']+r['rations']
        for k,c in cities.items():
            expected=(c.grain,c.gold,c.reserves,grain_market.available(s,k,'buy') or 0,
                military_budget.active_garrison(s,c,absent),outgoing[k],incoming[k],reserved[k],
                logistics._pool(s)['cities'][k]['policy']['reserve_grain'])
            assert self.rebuilt[self.ids[k]]==expected,(k,expected,self.rebuilt[self.ids[k]])
        stats['verified_cities']=len(cities);stats['shadow_ms']=(perf_counter()-check)*1000
    def exchange(self,frame,stats,kind):
        start=perf_counter()
        if probeFormat=='binary':
            payload=array('i',frame)
            assert payload.itemsize==4 and sys.byteorder=='little'
        else:payload=json.dumps(frame,separators=(',',':'))
        built=perf_counter()
        reply=probeExchange(payload)
        returned=perf_counter()
        if probeFormat=='binary':
            out=array('q');out.frombytes(bytes(reply.to_py()));out=list(out)
        else:out=json.loads(reply)
        stats.update(kind=kind,encode_ms=(built-start)*1000,roundtrip_ms=(returned-built)*1000,
                     reconstruction_ms=(perf_counter()-returned)*1000)
        self.log['frames'].append(stats)
        return out
    def finish(self):return dict(phases=self.rows)

"""Product-side trace compared to the archived five timer calls, using only their abstract receipts."""
from pathlib import Path
import hashlib,json,sys
w=Path.cwd()
sys.path[:0]=[str(w/'tests'),str(w/'source')]
from browser_field_ambush_fixture import prepared,cast,ATTACKER,DEFENDER
from remake import field_ambush
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
spec=json.loads((w/'docs/field-ambush-v310/protocol.json').read_text())
source=Path(sys.argv[1])/spec['original_oracle']
ref=json.loads(source.read_bytes())
assert sha(source)==spec['original_oracle_sha256']
assert ref['status']=='passed' and ref['actual_ROM_CPU_prefix_call_count']==5
g=prepared();cast(g);s,b=g.state,g.state.battle
g._end_tactical_side(s)
g._perform_battle_action(s,dict(kind='tactic',tactic=11,actor=DEFENDER,target=ATTACKER),'defenders','attackers',
                         finish=False,counter=True)
records=[]
for i,r in enumerate(ref['ticks']):
    if i:
        before={k:v.copy() for k,v in b['extended'][field_ambush.SLOTS].items()}
        g._end_tactical_side(s)
        assert b['extended'][field_ambush.SLOTS]==before
    slots=b['extended'][field_ambush.SLOTS]
    prev={k:v['remaining'] for k,v in slots.items()}
    g._end_tactical_side(s)
    after={k:slots[k]['remaining'] if k in slots else 0 for k in ('attackers','defenders')}
    assert set(prev.values())=={r['before'][-1]} and set(after.values())=={r['after'][-1]}
    assert (r['after'][0]==255)==(len(slots)==0)==(i==4)
    records.append(dict(scan=i+1,original_remaining=r['after'][-1],before=prev,after=after,active=list(slots)))
print(json.dumps(dict(source=spec['original_oracle'],source_sha256=sha(source),scope='Five archived original timer prefixes, not five uninterrupted original UI days',
                      native=records),indent=2))

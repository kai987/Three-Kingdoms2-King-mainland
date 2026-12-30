import checks
from remake import siege
from test_remake_battle_siege import castle_contact
for method in ('ladder','parley','ram','stone'):
 g=checks.fresh()
 b,a,t,_=castle_contact(g)
 def order(kind,**kw):g.command(kind,dict(battle_id=b['id'],**kw),g.revision)
 order('attack',actor=a['id'],target=t['id'])
 order('siege_form',formation=2,assault=method)
 for i in range(60):
  if 'siege' not in g.state.battle['extended'] or g.state.battle['extended'].get('duel'):break
  order('siege_orders',orders={k:'advance' for k in siege.KINDS})
  order('siege_step')
 print(method,i,g.state.phase)
 assert g.state.phase=='result'
 assert 'siege' not in g.state.battle['extended']

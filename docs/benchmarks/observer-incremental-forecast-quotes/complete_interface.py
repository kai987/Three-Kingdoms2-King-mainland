"""Supplemental matched Python vs resident-interface costs, using the same live primitive inputs."""

def full_python(game,state,owner):
    absent=city_economy.absent_troops(game,state)
    cities={k:c for k,c in state.cities.items() if c.owner==owner}
    outgoing=Counter();incoming=Counter();reserved=Counter()
    for r in logistics._pool(state)['convoys']:
        if r['owner']!=owner:continue
        outgoing[r['source']]+=r['cargo']['grain']+r['journeys'][-1]['supply']['remaining']
        if r['status']=='outbound' and not r['delivery_done'] and r['target_march'] is None and 'convoy_relief' not in r:
            incoming[r['target']]+=r['cargo']['grain']
    for r in strategic_granary.commitments(state):
        if r['owner']==owner:reserved[r['source']]+=r['load']+r['rations']
    sums={k:(c.grain,c.gold,c.reserves,grain_market.available(state,k,'buy') or 0,
             military_budget.active_garrison(state,c,absent),outgoing[k],incoming[k],reserved[k],
             logistics._pool(state)['cities'][k]['policy']['reserve_grain']) for k,c in cities.items()}
    return command_books.remaining(state,owner),sums

import random
from remake import ai_core, logistics_rules as rules, winter_forecast
rng = random.Random(736)
S = rules.LOSS_SCALE
rows = []
expected = []
for i in range(1200):
    need = rng.randrange(100000001)
    room = rng.randint(-10, 100000000)
    limit = rng.randrange(100000001)
    if i%7==0: need = rng.randrange(9)
    if i%13==0: limit = 0
    weights = [rng.randrange(180000) for _ in range(rng.randrange(1, 65))] if i%11 else None
    seasonal = [rng.randrange(S), rng.randint(1,240)] if i%3 else None
    rows.append(dict(needed=need,room=room,limit=limit,weights=weights,seasonal=seasonal))
    price=lambda load: rules._apply_weights(load,0,weights)[0]
    load, net = rules.minimum_shipment(need,min(limit,max(room,0)),price) if weights is not None else (0,0)
    if seasonal:
        net=min(net,winter_forecast.net_cargo(load,dict(cargo_loss_weight=seasonal[0],expected_arrival_days=seasonal[1])))
    expected.append([load,net])
assert ai_core.invoke('granary_shipments',loss_scale=S,lanes=rows)==expected
for invalid in [dict(loss_scale=0,lanes=[]),dict(loss_scale=S,lanes=[dict(rows[1],limit=-1)]),dict(loss_scale=S,lanes=[dict(rows[1],needed=2**64)])]:
    try: ai_core.invoke('granary_shipments',**invalid)
    except ValueError: pass
    else: raise AssertionError(invalid)
print('1200 valid lanes and 3 invalid requests passed')

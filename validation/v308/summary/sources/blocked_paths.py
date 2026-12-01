"""Controlled warehouse limit and single-corridor closure with real posting and return."""
from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch
import gzip
import json
from v308_corridors import advance
from v308_pairs import restore, write
from v308_boundaries import relay, OWNER, ROUTE, TARGET, ORIGIN
from remake import grain_units, logistics, route_network, transport_infrastructure as wharf
from remake.campaign import digest

p=ArgumentParser()
p.add_argument('save',type=Path)
p.add_argument('output',type=Path)
args=p.parse_args()
saved=json.loads(gzip.decompress(args.save.read_bytes()))
result={}
for case in ('full_warehouse','closed_road'):
    game=restore(saved,308);s=game.state;s.phase='ai'
    with grain_units.using(s):
        escort=relay(game,810)
        s.phase='city'
        if case=='full_warehouse':
            s.cities[TARGET].grain=logistics.LIMIT
            assert not wharf.planned_receipts(game,s,OWNER,9)
            # Keep the warehouse boundary fixed for the first shipment by using
            # the published daily travel stages before any unrelated city debit.
            prepared=wharf.prepare_day(game,s)
            for day in range(1,19):
                wharf.advance_day(game,s,day,prepared)
            active=next(iter(wharf.jobs(s)))
            assert active['arrival']==17 and active['balances']['delivery']==0
            result[case]=dict(tick=active['arrival'],delivered=active['balances']['delivery'],
                retained_in_cargo=active['balances']['cargo'],return_started=active['returning'])
            continue
        real=route_network.available
        def closed(route,year=None,month=None):
            return False if route.get('id')==ROUTE else real(route,year,month)
        with patch.object(route_network,'available',closed):
            before=digest(game.to_dict())
            assert not wharf.planned_receipts(game,s,OWNER,9) and digest(game.to_dict())==before
            advance(game)
            row=next(iter(wharf.jobs(s)))
            assert row['blocked']=='road_closed' and row['balances']['meals']>0 and escort in game._march_ids(s)
            result[case]=dict(blocked=row['blocked'],meals=row['balances']['meals'],still_assigned=True)
        game=restore(game.export_save(compact=True),0)
        for _ in range(20):
            advance(game)
            if not list(wharf.jobs(game.state)):
                break
        terminal=game.state.extension[wharf.POOL]['history'][-1]['terminal']
        assert terminal['city']==ORIGIN and escort not in game._march_ids(game.state)
        result[case]['reopened_return']=terminal
write(args.output,result)

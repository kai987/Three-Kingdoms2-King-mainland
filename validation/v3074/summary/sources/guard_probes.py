"""Trip each guard with a synthetic read-only quote. A guard fires before any writer runs."""
from unittest.mock import patch
from remake import command_books, logistics, regional_market
from v3074_quote import shadow
from v3074_boundaries import fixture_state
from v3074_protocol import require


def probes(catalog,world):
    original=fixture_state(world)
    rows=[]
    for expression,method in [
        ('rng','next'),('game','command'),('game','_queue_march'),('game','_complete_turn'),
        ('game','load_save'),('game','_end_turn'),('game','_ai'),('game','_arrivals'),('game','_emit_event'),
        ('logistics','dispatch'),('logistics','_auto_transfer_city'),('market','procure'),('market','start'),
        ('books','spend')]:
        def inject(game,state,*unused):
            obj=dict(rng=state.rng,game=game,logistics=logistics,market=regional_market,books=command_books)[expression]
            # Verify that the guard intercepted this exact entry before invoking it.
            from unittest.mock import Mock
            guard=getattr(obj,method)
            require(isinstance(guard,Mock) and isinstance(guard.side_effect,AssertionError),'unguarded writer')
            guard()
        try:
            with patch.object(logistics,'_target',side_effect=inject):
                shadow(catalog,original,'xiangyang')
        except AssertionError as exc:
            require(str(exc)=='Forbidden shadow call '+method,'wrong guard')
            rows.append(dict(target=expression+'.'+method,outcome='rejected_before_execution'))
        else:raise ValueError('blocked entry unexpectedly returned')
    require(original.rng.state==world['rng']['state'] and original.rng.draws==world['rng']['draws'],'outer RNG changed')
    return rows

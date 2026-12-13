"""Separate diagnostic commands, never used as latency observations."""
from collections import Counter
import json
from statistics import median

from experiment import ARMS, RAW, read


def sample(row,reference,misses,turn):
    assert all(row[k]==reference[k] for k in ('turn','view','rng','save'))
    detail,abi=row['detail'],row['abi']
    functions=detail['functions']
    counters=detail['counts']
    route,meals=detail['seasonal'],detail['meals']
    assert detail['calls']==abi['calls']==functions['ai_core._web_request'][0]
    assert detail['input_chars']<=abi['input'] and detail['output_chars']<=abi['output']
    assert counters['forecast_rows']==counters['ai_rows']+counters.get('other_rows',0)
    assert counters['ai_plans']+counters.get('other_plans',0)==functions['faction_economy.plan'][0]
    assert route['misses']+meals['misses']==functions['winter_forecast._project'][0]
    assert (misses['profile'],misses['expected']+misses['strict'])==(meals['misses'],route['misses'])
    assert turn==reference['turn']
    def inclusive(fn):
        return functions.get(fn,[0,0])[1]
    def calls(fn):
        return functions.get(fn,[0])[0]
    return dict(**counters,observer_ms=row['ms'],gc_ms=detail['gc_ms'],gc_count=detail['collections'],
                collected=detail['objects_collected'],heap_start=row['before'],heap_end=row['after'],
                abi_calls=abi['calls'],input_bytes=abi['input'],output_bytes=abi['output'],
                abi_json_ms=sum(detail['abi_python_json_ms'].values()),
                abi_total_ms=inclusive('ai_core._web_request'),
                js_round_trip_ms=inclusive('ai_core.javascript_round_trip'),
                js_copy_ms=abi['prepare']+abi['decode'],kernel_ms=abi['compute'],
                quote_routes=route['misses'],route_hits=route['hits'],meal_hits=meals['hits'],
                quote_meals=meals['misses'],forecast_requests=calls('winter_forecast.estimate'),
                seasonal_ms=inclusive('winter_forecast._project'),
                projection_inputs_ms=inclusive('remake.winter_forecast._projection_inputs'),
                passes=calls('transport_candidates.Pass.build'),batch_reads=calls('RouteBatch.__init__'),
                offer_refreshes=calls('transport_offer_cache.CityOfferCache.refresh'),
                cache_clears=calls('CityOfferCache.clear'),book_builds=calls('_PlanInputs.__init__'),
                full_basis_checks=calls('_PlanInputs.basis'),copies=calls('Forecast.for_batch'),
                shallow_copies=calls('Forecast.for_plan'),copy_ms=inclusive('Forecast.for_batch')+inclusive('Forecast.for_plan'),
                basis_ms=inclusive('_PlanInputs.basis'),offer_refresh_ms=inclusive('transport_offer_cache.CityOfferCache.refresh'),
                build_ms=inclusive('transport_candidates.Pass.build'),
                enumeration_ms=inclusive('transport_candidates.Pass._city_routes'),
                allocation_ms=inclusive('transport_allocation.select'),
                **{'phase/'+k:v for k,v in detail['exclusive_phase_ms'].items()})


def verify():
    parity=read('parity')
    results={}
    for arm in ARMS:
        native=read(f'overlap-{arm}',RAW)
        control=read('736-A',RAW)
        profiles=[read(f'profile-{i}-{arm}',RAW) for i in range(3)]
        assert all(r['browser']==control['browser'] and r['mode']=='diagnostic' for r in profiles)
        for view,n,*samples in zip(control['views'],native,*(r['samples'] for r in profiles),strict=True):
            turn=view['turn']
            assert all(n[k]==view[k] for k in ('turn','save','rng'))
            misses=n['misses']
            rows=[sample(r,view,misses,turn) for r in samples]
            summary={k:median(row.get(k,0) for row in rows) for k in sorted(set().union(*rows))}
            summary['strict_profile_overlap']=sum(misses.get(k,0) for k in ('profile_then_strict','strict_then_profile'))
            assert all(row['ai_rows']==parity['economic'][str(turn)][arm+'_rows'] for row in rows)
            results.setdefault(turn,{})[arm]=summary
    return results


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))

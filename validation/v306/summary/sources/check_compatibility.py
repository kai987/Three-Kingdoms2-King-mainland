"""Exercise actual no-weather and mixed-water commands, plus forecast fallbacks."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('developer',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    developer=a.developer.resolve()
    sys.path[:0]=[str(developer/'source'),str(developer/'tools/economy-balance')]
    from common import Catalog, HeadlessCampaign
    from remake import army_ration_budget as budget, winter_forecast, winter_travel
    from remake.campaign import digest
    from remake.march_core import using_backend
    from v305_observe import strategy

    catalog=Catalog(developer/'game/data/campaigns/208-10.json')
    fixture=dict(source='wuchang',target='qichun',officers=[302],route_mode='river')

    def make(active, weather):
        game=HeadlessCampaign(catalog,record_journal=False)
        opts=dict(faction='wu',seed=2026)
        if weather:
            opts.update(weather_rules_version=23,weather_forecast_version=231)
        if active:
            opts[budget.FIELD]=306
        game.command('new',opts,0)
        return game

    def transact(game, name, payload):
        game.command(name,payload,game.revision)

    def world(game):
        doc=game.to_dict()
        doc['extension'].pop(budget.FIELD,None)
        return digest(doc),doc['rng']

    def act(active,weather):
        with strategy(211):
            g=make(active,weather)
            s=g.state
            q=g._travel_path(s,fixture['source'],fixture['target'],s.player,'river')
            modes=[part.mode for part in winter_travel.plan(g,q)]
            assert 'plain' in modes and 'river_downstream' in modes and 'embark' in modes
            old=s.cities[fixture['source']].grain
            area=[world(g)]
            with patch.object(winter_forecast,'ration_profile',wraps=winter_forecast.ration_profile) as observe:
                transact(g,'transfer',fixture)
                march=g.state.extension['travel']['marches'][0]
                chosen=march['supply']['loaded']
                assert old-g.state.cities[fixture['source']].grain==chosen
                area.append(world(g))
                transact(g,'end_turn',{})
                area.append(world(g))
                if g.state.phase=='ai':
                    transact(g,'ai',dict(turn=g.state.turn))
                    area.append(world(g))
                if g.state.phase=='arrivals':
                    transact(g,'arrivals',{})
                    area.append(world(g))
                assert bool(observe.call_count)==(active and weather)
            return dict(modes=modes,debit=chosen,states=area,phase=g.state.phase,
                        weather_forecast_calls=observe.call_count)

    effective=dict()
    for backend in ('python','rust'):
        with using_backend(backend):
            none=act(False,False)
            no_weather=act(True,False)
            assert no_weather==none
            real=act(True,True)
            game=make(True,True)
            state=game.state
            quote=game._travel_path(state,'wuchang','qichun','wu','river')
            before=world(game)
            # Use a real bounded projection object with only the outcome
            # marker overridden in this fixed fixture.
            projected=winter_forecast.ration_profile(game,state,quote,position=0,
                stop=quote['days']*winter_travel.QUANTA,ordinal=270,start_in=0)[0]
            with patch.object(winter_forecast,'ration_profile',return_value=(projected._replace(bounded=True),())):
                fallback=budget.segment(game,state,quote,'wu')
            assert fallback.reason=='bounded_forecast' and fallback.weight==fallback.basic
            assert world(game)==before
            effective[backend]=dict(no_weather=no_weather,mixed=real,bounded_weight=fallback.weight)
    assert effective['python']==effective['rust']
    a.output.write_text(json.dumps(dict(status='passed',scenario='208-10',fixture=fixture,
                    catalog_sha256=sha256((developer/'game/data/campaigns/208-10.json').read_bytes()).hexdigest(),
                    observed=effective),indent=2,ensure_ascii=False)+'\n')
    print('real mixed water-land command and no-weather fallback equal under both backends')


if __name__=='__main__':
    main()

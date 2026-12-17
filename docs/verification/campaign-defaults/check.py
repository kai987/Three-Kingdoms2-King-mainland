"""Check both UI seats in every current scenario using the shipped new-game payload."""
from pathlib import Path
import json
import subprocess
import sys

root = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'source'))
from remake.session import CampaignSession

rules = json.loads(subprocess.check_output(['node','-e',"""
const src=require('node:fs').readFileSync('game/app.js','utf8');
const a=src.indexOf('function newCampaignRules()'), b=src.indexOf('function selectFaction()',a);
if(a<0||b<a)throw Error('No campaign rule factory');
const get=require('node:vm').runInNewContext(src.slice(a,b)+';newCampaignRules');
const first=get();
first.weather_options.exceptional_cold_wave=false;
if(!get().weather_options.exceptional_cold_wave)throw Error('Mutable campaign options leaked');
console.log(JSON.stringify(get()));
"""],cwd=root))
versions = dict(disaster_rules_version=15,public_granary_version=1,ai_logistics_strategy_version=212,
    weather_rules_version=23,weather_forecast_version=231,army_ration_budget_rules_version=306,
    node_refill_rules_version=3062,node_wait_rules_version=307,route_safety_rules_version=3053,
    transport_emergency_rules_version=222,regional_market_rules_version=301,
    transport_capacity_rules_version=303,transshipment_rules_version=304,transport_infrastructure_rules_version=308,
    transport_coordination_rules_version=30412,grain_timing_rules_version=3083,
    monsoon_cargo_rules_version=3089,monsoon_followup_rules_version=30810,
    strategic_granary_rules_version=3021,field_ambush_rules_version=310)
assert {k:v for k,v in rules.items() if k.endswith('_version')} == versions
paths = sorted((root/'game/data/campaigns').glob('[0-9]*.json'))
assert len(paths)==29
for path in paths:
    session = CampaignSession([path],record_journal=False)
    scenario, catalog = next(iter(session.catalogs.items()))
    for seat in (next(iter(catalog.factions)),'observer'):
        session.command('new', dict(scenario=scenario,faction=seat,seed=2026,difficulty='normal',
                                    lifespan='historical',**rules),session.revision)
        state = session.game.state
        x = state.extension
        actual = {k:x.get(k) for k in versions}
        actual.update(disaster_rules_version=x['road_disasters']['version'], public_granary_version=x['public_granary']['version'])
        assert actual==versions, (scenario,seat,{k:actual[k] for k in actual if actual[k]!=versions[k]})
        assert x['winter_weather']['options']['exceptional_cold_wave']
        assert x['regional_trade_automation'] and x['route_safety_mode']=='full'
        assert x['transport_capacity']['features']['double_dispatch']
        assert all(x['strategic_granary']['features'][k] for k in ('proactive','winter','relay','coordination','return_safety'))
        assert 'epidemics' in x['road_disasters'] and state.player==seat
        save=session.export_save(compact=True)
        session.load_save(save,session.revision)
        assert session.export_save(compact=True)==save
        print(json.dumps(dict(scenario=scenario,seat=seat,seed=state.seed,versions=actual,
                              events=[e['kind'] for e in x['events']['items']],roundtrip=True),sort_keys=True,separators=(',',':')),flush=True)

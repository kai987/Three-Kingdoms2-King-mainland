/* Older rule combinations are tested through the game's file importer.
 * Build a real first-turn save with the matching campaign service. */
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';

export async function loadLegacyCampaign(page,changes={},seat=null,{compiledRoads=false}={}){
 const scenario=await page.locator('#scenario').inputValue();
 const faction=seat??await page.locator('input[name=faction]:checked').inputValue();
 const rules={
  weather_rules_version:23,weather_forecast_version:231,weather_options:{exceptional_cold_wave:true},
  transport_emergency_rules_version:222,regional_market_rules_version:301,regional_trade_automation:true,
  strategic_granary_rules_version:3021,strategic_granary_options:{
   proactive:true,winter:true,relay:true,coordination:true,return_safety:true},
  transport_capacity_rules_version:303,transport_capacity_options:{double_dispatch:true},
  transshipment_rules_version:304,transport_infrastructure_rules_version:3043,
  transport_coordination_rules_version:30412,route_safety_rules_version:3053,route_safety_mode:'full',
  army_ration_budget_rules_version:306,node_refill_rules_version:3062,node_wait_rules_version:307,
  ai_logistics_strategy_version:212,seed:Number(await page.locator('#seed').inputValue()),scenario,faction,
  difficulty:await page.locator('#difficulty').inputValue(),lifespan:await page.locator('#lifespan').inputValue(),
  ...changes
 };
 const script=`import json,sys
from pathlib import Path
sys.path.insert(0,'source')
from remake.session import CampaignSession
if ${compiledRoads?'True':'False'}:
    sys.path.insert(0,'tests')
    from campaign_fixtures import CompiledRoadSession as CampaignSession
payload=json.load(sys.stdin)
path=Path('game/data/campaigns')/(payload['scenario'].removeprefix('mainland')+'.json')
session=CampaignSession([path],record_journal=False)
session.command('new',payload,session.revision)
print(json.dumps(session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const buffer=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),input:JSON.stringify(rules),timeout:90000,maxBuffer:4*1024*1024
 });
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'legacy-campaign.json',mimeType:'application/json',buffer});
 await page.locator('#dialog').waitFor({state:'hidden',timeout:120000});
 await page.locator('#begin').waitFor({state:'hidden',timeout:120000});
 const actual=await page.evaluate(async()=>{
  const {state}=await (await fetch('/api/save')).json();
  return [state.player,state.seed,state.extension.road_disasters?.version??0];
 });
 assert.deepEqual(actual,[faction,rules.seed,rules.disaster_rules_version??0]);
}

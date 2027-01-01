'use strict';
// Standalone campaign snapshots. Verify the actual event validator and routing.
const assert=require('node:assert/strict');
const {validEvent,sceneForEvent}=require('../../game/events.js');
const {scenes}=require('../../docs/verification/oils79/prompts.json');
const a='san14-candidate-0952',b='san14-candidate-0565',c='san14-candidate-0553';
const world={audience:'world',person_ids:[]};
const details={
 prevention_improved:{actor:a,gold:56,gain:11,repair:1,preparedness_before:43,preparedness_after:54,damage_before:1,damage_after:0},
 officer_treated:{actor:a,target:a,gold:50,before:40,after:80},
 officer_studied:{actor:a,target:a,gold:10,before:79,after:88,bonus:9},
 grain_traded:{actor:a,direction:'buy',batches:3,grain:300,gold:30,rate:10},
 equipment_bought:{actor:a,target:a,slot:'weapon',item:4,previous:0,gold:250},
 city_developed:{actor:a,development:'land',gold:12,before:80,after:90,gain:10,governance_before:50,governance_after:51},
 civil_unrest:{governance:25,category:'resources',gold_loss:10,grain_loss:50,population_loss:0,land_loss:0,industry_loss:0},
 treasure_found:{actor:a,amount:1,chance:60,gold:20},
 treasure_search_failed:{actor:a,amount:0,chance:60,gold:20},
 treasure_sold:{actor:a,amount:2,gold:200},
 governor_assigned:{governor:a,mode:'manual'},
 officer_rewarded:{actor:a,target:b,kind:'gold',amount:100,gain:5,loyalty_before:80,loyalty_after:85},
 domestic_report:{gold:30,grain:100,reserves:0,morale:0,cities:1,reason:'month'},
 equipment_acquired:{actor:a,target:a,from_person:b,slot:'weapon',item:6,previous:0,method:'duel',battle_id:'battle-1',chance:30,roll:29}
};
const fields={
 child_birth:{person_ids:[],city_ids:[],details:{father:'劉備',mother:'甘氏',children:['劉伯安','劉明英']}},
 city_harvest:{month:10,person_ids:[],details:{bonuses:[148]}},
 city_captured:{...world,factions:['wei','shu']},
 city_upgraded:{...world,year:240,month:1,details:{from_tier:'large',to_tier:'giant',income:{gold:90,grain:180,reserves:45}}},
 city_renamed:{...world,year:219,month:1,city_ids:['qiao'],details:{from_name:'小沛',to_name:'譙郡'}},
 civil_unrest:{person_ids:[]},domestic_report:{person_ids:[]},new_year:{...world,month:1},
 equipment_acquired:{person_ids:[a,b]},officer_rewarded:{person_ids:[a,b]},
 prevention_improved:{day:11},
 faction_ended:{...world,factions:['wei']},
 faction_founded:{...world,year:184,month:11,turn:28,person_ids:['historical-beigong-boyu','historical-li-wenhou'],city_ids:['jincheng'],factions:['beigong_boyu'],
  details:{founding_id:'liangzhou-revolt-184-11',reason:'formed',reserves:1200}},
 faction_coup_skipped:{...world,year:186,month:12,turn:103,person_ids:['historical-bian-zhang','historical-beigong-boyu','historical-li-wenhou','san14-candidate-0166'],
  city_ids:[],factions:['bian_zhang'],details:{coup_id:'han-sui-coup-186-12',reason:'conditions_changed',released_troops:0}},
 wedding:{...world,kind:'historical_sun_liu_marriage',year:209,month:12,person_ids:[a,b,c],factions:['shu','wu'],city_ids:['wujun','nanjun']}
};
function fixture(key){
 const kind=key.replaceAll('-','_');
 const row={id:1,kind,year:201,month:7,day:1,turn:56,person_ids:[a],city_ids:['home'],factions:['shu'],
  audience:'player',details:details[kind]||{},...fields[kind]};
 if(key.startsWith('weather-'))Object.assign(row,world,{kind:'regional_disaster',details:{hazard:key.slice(8),counts:[0,1,0],rates:[1,3,6]}});
 if(key.startsWith('road-'))Object.assign(row,world,{city_ids:['home','enemy'],factions:[],details:{
  source:'earthquake',event:'quake-190-11',duration:3,piece:'d7536f2b01c6978a',magnitude:68,intensity:9,radius_km:78,roads:2,towns:[['enemy',6]]}});
 if(key.startsWith('staff-'))Object.assign(row,world,{details:{staff_id:'clerk-000001',name:'王安',portrait:'clerk-1',reason:'filled'}});
 assert(validEvent(row),key);
 assert.equal(sceneForEvent(row),key);
 return row;
}
const catalog={
 cities:Object.entries({home:'鉅鹿',enemy:'京兆',wujun:'吳',nanjun:'江陵',jincheng:'金城',qiao:'譙郡'}).map(([id,name])=>({id,name})),
 factions:Object.entries({shu:'劉備',wu:'孫權',wei:'曹操',beigong_boyu:'北宮伯玉',bian_zhang:'邊章'}).map(([id,name])=>({id,name})),
 library:Object.entries({[a]:'劉備',[b]:'孫尚香',[c]:'孫權','historical-beigong-boyu':'北宮伯玉','historical-li-wenhou':'李文侯',
  'historical-bian-zhang':'邊章','san14-candidate-0166':'韓遂'}).map(([person_id,name])=>({person_id,name}))
};
module.exports={catalog,rows:Object.fromEntries(Object.keys(scenes).map(key=>[key,fixture(key)]))};

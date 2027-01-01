/* Immutable scenario metadata stays in this tab; saved game JSON is untouched. */
'use strict';
(function(root){
 function scenarioSnapshot(rows){
  // Pack the large verified JSON array once. Each view receives its own writable objects.
  // Preserve negative zero if a future catalog includes it (JSON.stringify normalizes it).
  let negativeZero=false;
  const text=JSON.stringify(rows,(_key,value)=>{
   if(Object.is(value,-0))negativeZero=true;
   return value;
  });
  if(negativeZero){
   const original=structuredClone(rows);
   return ()=>structuredClone(original);
  }
  return ()=>JSON.parse(text);
 }
 // Shared geometry is large. Most turns only need titles and dates.
 // Give every view and every scenario its own writable value on first
 // use, including when assigned before the original field is read.
 function packedSnapshot(packed){
  if(packed?.schema!=='tk2-scenario-previews-v1'||!Array.isArray(packed.rows)||
     !Array.isArray(packed.shared))throw Error('Invalid packed scenarios');
  const tables=packed.shared.map(t=>scenarioSnapshot(t.value));
  const rows=scenarioSnapshot(packed.rows.map(r=>r.values));
  const links=packed.rows.map(({values,refs})=>Object.entries(refs).map(([key,index])=>{
   if(!Number.isSafeInteger(index)||packed.shared[index]?.field!==key||
      Object.hasOwn(values,key)||key==='__proto__')throw Error('Invalid scenario field');
   return [key,tables[index]];
  }));
  return ()=>{
   const scenarios=rows();
   scenarios.forEach((row,i)=>{
    for(const [key,read] of links[i]){
     const set=value=>Object.defineProperty(row,key,{enumerable:true,configurable:true,writable:true,value});
     Object.defineProperty(row,key,{enumerable:true,configurable:true,set,
      get(){const value=read();set(value);return value;}});
    }
   });
   return scenarios;
  };
 }
 function create(){
  const catalogs=new Map();let current='',routeCache=null,scenarioCache=null;
  function hydrate(value){
   if(!value||value.transport!=='tk2-view-v1')return value;
   const token=value.catalog_token;
   if(typeof token!=='string'||!(/^[a-f0-9]{64}$/).test(token)||!value.view?.catalog)throw Error('Invalid view cache');
   let fixed=value.static_catalog||catalogs.get(token);
   if(!fixed||!Array.isArray(fixed.library)||!Array.isArray(value.view.catalog.library))throw Error('Missing view catalog');
   const byId=new Map(fixed.library.map(row=>[String(row.id),row]));
   const library=value.view.catalog.library.map(row=>{
    const base=byId.get(String(row.id));if(!base)throw Error('Unknown view person');
    return {...base,...row};
   });
   if(library.length!==fixed.library.length||new Set(library.map(row=>String(row.id))).size!==library.length)throw Error('Invalid view people');
   let travel=value.view.catalog.travel_quotes;
   const routeToken=value.quote_token;
   if(routeToken!==undefined){
    if(typeof routeToken!=='string'||!(/^[a-f0-9]{64}$/).test(routeToken))throw Error('Invalid route token');
    if(travel===undefined){if(routeCache?.token!==routeToken)throw Error('Missing route quotes');travel=routeCache.quotes;}
    if(!travel||typeof travel!=='object'||Array.isArray(travel))throw Error('Invalid route quotes');
   }
   const scenarioToken=value.scenarios_token;
   let sharedScenarios=scenarioCache;
   if(scenarioToken!==undefined){
    if(typeof scenarioToken!=='string'||!(/^[a-f0-9]{64}$/).test(scenarioToken))throw Error('Invalid scenarios token');
    if(Object.hasOwn(value,'packed_scenarios')){
     sharedScenarios={token:scenarioToken,read:packedSnapshot(value.packed_scenarios)};
    }else if(Object.hasOwn(value,'shared_scenarios')){
     if(!Array.isArray(value.shared_scenarios))throw Error('Invalid shared scenarios');
     sharedScenarios={token:scenarioToken,read:scenarioSnapshot(value.shared_scenarios)};
    }
    if(sharedScenarios?.token!==scenarioToken)throw Error('Missing shared scenarios');
   }
   const dynamic={...value.view.catalog};
   if(value.convoys_from_ledger){
    const convoys=value.view.game?.extension?.logistics?.convoys;
    if(!Array.isArray(convoys)||!dynamic.logistics)throw Error('Missing convoy ledger');
    dynamic.logistics={...dynamic.logistics,convoys:structuredClone(convoys)};
   }
   if(value.employee_ids){
    const staff=dynamic.civil_staff;
    const people=new Map(staff.people.map(person=>[person.id,person]));
    const cities=Object.fromEntries(Object.entries(staff.cities).map(([key,city])=>[key,{
     ...city,employees:city.employees.map(id=>{
      if(!people.has(id))throw Error('Missing city employee');
      return structuredClone(people.get(id));
     })
    }]));
    dynamic.civil_staff={...staff,cities};
   }
   const shared=scenarioToken===undefined?{}:{scenarios:sharedScenarios.read()};
   // Commit cache state only after the entire response has passed validation.
   catalogs.delete(token);catalogs.set(token,fixed);
   while(catalogs.size>2)catalogs.delete(catalogs.keys().next().value);
   if(routeToken!==undefined)routeCache={token:routeToken,quotes:travel};
   scenarioCache=sharedScenarios;
   current=token+(routeToken===undefined?'':':'+routeToken);
   return {...value.view,catalog:{...fixed,...dynamic,...shared,library,...(routeToken===undefined?{}:{travel_quotes:travel})}};
  }
  return {hydrate,sharedRows:typeof structuredClone==='function',token:(sharedScenarios=false)=>sharedScenarios
   ?'scenarios-v1|'+current+'|'+(scenarioCache?.token||''):current,
   clear(){catalogs.clear();current='';routeCache=null;scenarioCache=null;}};
 }
 const api={create};if(typeof module==='object'&&module.exports)module.exports=api;else root.GameViewCache=api;
})(typeof window==='object'?window:globalThis);

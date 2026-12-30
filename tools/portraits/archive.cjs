// Offline validator for the Map 5.58 archive. Never bundled into the game.
'use strict';
 const pathPattern=/^\/assets\/portraits\/(?:original|generated)\/[A-Za-z0-9_-]+\.png$/;
 const enhancedPathPattern=/^\/assets\/portraits\/enhanced\/[A-Za-z0-9_-]{1,128}\.png$/;
 const personPattern=/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;
 function validIndex(value){
  if(!value||value.schema!=='tk2-portraits-v1'||!Number.isInteger(value.width)||value.width<1||value.width>256||
   !Number.isInteger(value.height)||value.height<1||value.height>256||!value.people||typeof value.people!=='object'||Array.isArray(value.people))throw new Error('Invalid portrait index');
  const people=Object.create(null);
  for(const[id,row]of Object.entries(value.people)){
   if(!personPattern.test(id)||!row)throw new Error('Invalid portrait entry');
   if(row.kind==='generic_placeholder'){
    if(row.original_id!==null||['path','enhanced','refined','white'].some(key=>Object.hasOwn(row,key)))throw new Error('Invalid generic portrait entry');
    people[id]=Object.freeze({kind:row.kind,original_id:null});
    continue;
   }
   if(!['nes_original','generated'].includes(row.kind)||!pathPattern.test(row.path)||
    (row.kind==='nes_original'&&(!Number.isInteger(row.original_id)||row.original_id<0||row.original_id>236)))throw new Error('Invalid portrait entry');
   const entry={path:row.path,kind:row.kind,original_id:row.kind==='nes_original'?row.original_id:null};
   if(Object.prototype.hasOwnProperty.call(row,'enhanced')){
    const variant=row.enhanced;
    if(!variant||typeof variant!=='object'||Array.isArray(variant)||typeof variant.path!=='string'||!enhancedPathPattern.test(variant.path)||variant.width!==128||variant.height!==160||
     (Object.prototype.hasOwnProperty.call(variant,'rendering')&&!['nearest4x','redrawn128'].includes(variant.rendering)))throw new Error('Invalid enhanced portrait entry');
    entry.enhanced=Object.freeze({path:variant.path,width:variant.width,height:variant.height,...(variant.rendering?{rendering:variant.rendering}:{})});
   }
   for(const kind of ['refined','white']){
    if(!Object.prototype.hasOwnProperty.call(row,kind))continue;
    const variant=row[kind];
    if(!entry.enhanced||!/^[a-z0-9-]{1,128}$/.test(id)||!variant||typeof variant!=='object'||Array.isArray(variant)||
      variant.path!==`/assets/portraits/${kind}/${id}.png`||variant.width!==512||variant.height!==640)throw new Error(`Invalid ${kind} portrait entry`);
    entry[kind]=Object.freeze({path:variant.path,width:variant.width,height:variant.height});
   }
   if(entry.white)entry.thumbnail=Object.freeze({path:`/assets/portraits/thumb/${id}.webp`,width:128,height:160});
   people[id]=Object.freeze(entry);
  }
  const sourceVersion=value.sources?.['portrait-white.json'];
  const thumbnailVersion=typeof sourceVersion==='string'&&/^[0-9a-f]{64}$/.test(sourceVersion)?sourceVersion:null;
  return Object.freeze({schema:value.schema,width:value.width,height:value.height,people:Object.freeze(people),thumbnailVersion});
 }
module.exports={validIndex};

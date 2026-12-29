'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');

test('browser save inspection reads new bytes every time and preserves the full JSON',async()=>{
 const {readSave,decodeSnapshot}=await import('./browser_snapshot.mjs');
 const save={checksum:'abc',state:{turn:1,officers:{'12':{name:'劉備'}},pending:null,flags:[false,0]}};
 const view={game:{battle:null},catalog:{status:'待機中'}};
 let raw=JSON.stringify(save),ok=true;
 const page={evaluate:fn=>vm.runInNewContext('('+fn+')()',{fetch:async path=>{
  assert.equal(path,'/api/save');
  return {ok,text:async()=>raw};
 }})};
 const first=await readSave(page);
 assert.deepEqual(first,save);
 first.state.officers['12'].name='';
 assert.deepEqual(await readSave(page),save);
 assert.deepEqual(decodeSnapshot({save:raw,view}),{save,view});
 for(const state of [view,{view}]){
  assert.deepEqual(decodeSnapshot({save:raw,rawState:JSON.stringify(state)}),{save,view});
 }
 raw=JSON.stringify({...save,checksum:'changed'});
 assert.equal((await readSave(page)).checksum,'changed');
 raw='{';
 await assert.rejects(readSave(page),SyntaxError);
 assert.throws(()=>decodeSnapshot({save:'{}',rawState:raw}),SyntaxError);
 ok=false;
 await assert.rejects(readSave(page),/Save inspection failed/);
});

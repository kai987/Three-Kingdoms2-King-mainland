'use strict';
const assert=require('node:assert/strict');
const installed=require('../../docs/verification/art55/installed.json');
const sheets=require('../../docs/verification/art55/sheets.json');
const refs=require('../../docs/verification/art54/references.json');
const {inputs}=require('../../docs/verification/art55/inputs.json');
const first=require('../../docs/verification/art55/first.json');
const retakes=require('../../docs/verification/art55/retakes.json');
const fs=require('node:fs'),crypto=require('node:crypto');
const hash=path=>crypto.createHash('sha256').update(fs.readFileSync(path)).digest('hex');
const pages={...first,...retakes};
const selected=new Set(),available=new Set(Object.values(first).flatMap(page=>page.ids));
assert.equal(Object.keys(installed).length,166);
assert.equal(available.size,166);
assert.equal(new Set(Object.values(installed).map(t=>t.key)).size,162);
assert.equal(Object.keys(sheets).length,inputs.length);
assert.equal(Object.keys(refs).length,53);
assert.equal(new Set(Object.values(installed).filter(t=>t.cover).map(t=>t.key)).size,6);
for(const r of Object.values(refs))assert.equal(hash(require('node:path').resolve(__dirname,'../..',r.path)),r.sha,r.path);
assert.deepEqual(Object.keys(pages),inputs.map(s=>s.key));
for(const {key,sha,refs:guides} of inputs){
 const {grid,ids}=pages[key],sheet=sheets[key];
 assert.equal(sheet.sha,sha);
 assert.equal(sheet.width,sheet.height);
 assert.equal(sheet.x.length,grid+1);
 assert.equal(sheet.y.length,grid+1);
 assert(ids.length<=grid*grid);
 assert.deepEqual(Object.values(sheet.cells).map(r=>r.id),ids);
 assert(sha.match(/^[0-9a-f]{64}$/));
 assert(guides[0][0].endsWith('/'+key+'.png'));
}
function verify(p,id,old,actual,width){
 const t=installed[p];
 assert(t&&available.delete(+id),p);
 assert.deepEqual([t.id,t.key,t.group,t.mirror,t.sha,t.side],[+id,old.key,old.group,old.mirror,actual,width],p);
 assert.notEqual(t.base,t.sha,p);
 assert(!selected.has(t.source),p);selected.add(t.source);
 const [name,slot]=t.source.split('-'),sheet=sheets[name],row=sheet.cells[t.source];
 assert(!row.reason&&pages[name].ids[Number(slot)-1]===+id,p);
 for(const [k,v] of Object.entries(row))assert.deepEqual(t[k],v,p+' '+k);
 const {yaw,pitch,left,top,side,gap}=t;
 assert(side>=274&&left>=0&&top>=0&&left+side<=sheet.width&&top+side<=sheet.height,p);
 assert(gap>=side*.05&&gap<=side*.10&&t.passes>0&&t.passes<=2,p);
 assert(Math.abs(yaw)<=25&&pitch>-10&&pitch<=16&&(Math.abs(yaw)>=10||pitch<=0),p);
 assert(t.match>=.55&&t.nearest[1]<.85,p);
 assert.equal(t.cover,!!refs[id]);
 if(t.cover)assert(inputs.find(s=>s.key===name).refs[2][0].endsWith('/face-'+name+'.png'),p);
}
module.exports={verify,installed,available};

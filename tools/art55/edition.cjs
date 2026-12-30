'use strict';
// Use the reviewed selection, or the first eligible original per portrait path. Replaying is read-only
// unless --record (evidence) or --install (shipping assets) is explicitly supplied.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {base,dir,docs,range,old,sha,rev}=require('./plan.cjs');
const {first,retakes,collect,hasFace}=require('./results.cjs');
const {selected,missing,rows,sheets}=collect();
const {scope}=require('./choices.cjs');
const plan={...first,...retakes()},installed={},hashes=new Set(),inputs=[];
const record=process.argv.includes('--record'),install=process.argv.includes('--install');
assert.equal(Object.keys(sheets).length,Object.keys(plan).length);
assert.equal(Object.keys(rows).length,166);
assert.deepEqual(missing,[]);
assert.equal(new Set(range.map(i=>base[i].key)).size,162);
const young=dir+'chips/rc09-04.webp';
if(!fs.existsSync(dir+'ref/young-410.webp'))fs.copyFileSync(young,dir+'ref/young-410.webp');
assert.equal(sha(fs.readFileSync(dir+'ref/young-410.webp')),sha(fs.readFileSync(young)));
for(const [key,page] of Object.entries(plan)){
 const metadata=fs.readFileSync(dir+'raw/'+key+'.json');
 const raw=fs.readFileSync(dir+'raw/'+key+'.png');
 const sheet=sheets[key];
 assert.equal(sha(raw),sheet.sha);
 assert.deepEqual(Object.values(sheet.cells).map(r=>r.id),page.ids);
 const job=JSON.parse(metadata);
 assert(job.refs[0].endsWith('/ref/'+key+'.png')&&job.refs[1].endsWith('/ref/oil.png'));
 const refs=job.refs.map(f=>[f,sha(fs.readFileSync(f))]);
 inputs.push({key,sha:sheet.sha,metadata:sha(metadata),refs});
}
for(const i of range){
 const t=selected[i],info=base[i],p='/'+info.path;
 const slot=t.source.split('-')[0],sheet=sheets[slot],row=sheet.cells[t.source];
 assert.equal(row.id,i);
 assert(!row.reason);
 assert(t.left>=0&&t.top>=0&&t.side>=274&&t.left+t.side<=sheet.width&&t.top+t.side<=sheet.height);
 assert(Math.abs(t.yaw)<=25&&t.pitch>-10&&t.pitch<=16&&(Math.abs(t.yaw)>=10||t.pitch<=0),t.source);
 const file=dir+'chips/'+t.source+'.webp',data=fs.readFileSync(file),digest=sha(data);
 assert.equal(t.sha,digest);
 if(scope.includes(i))assert.equal(t.side,1080);
 assert(!hashes.has(digest));hashes.add(digest);
 assert(t.gap>=.05*t.side&&t.gap<=.10*t.side&&t.passes>=1&&t.passes<=2,t.source);
 assert(t.match>=.55&&t.nearest[1]<.85,t.source);
 if(hasFace(i))assert(inputs.find(r=>r.key===slot).refs.some(([f])=>f.endsWith('face-'+slot+'.png')));
 const before=old(i);
 assert.notEqual(sha(before),digest);
 installed[p]={...t,key:info.key,group:info.group,mirror:info.mirror,base:sha(before),baseSide:before.readUInt16LE(26)&16383,cover:hasFace(i)};
 const now=sha(fs.readFileSync('game'+p));
 assert(now===digest||install&&now===sha(before),'Unexpected asset '+p);
}
for(const [name,obj] of Object.entries({inputs:{rev,inputs},sheets,installed})){
 const file=docs+name+'.json';
 if(record)fs.writeFileSync(file,JSON.stringify(obj,null,1)+'\n');
 else assert.deepEqual(obj,JSON.parse(fs.readFileSync(file)));
}
if(install)for(const [p,t] of Object.entries(installed)){
 fs.copyFileSync(dir+'chips/'+t.source+'.webp','game'+p);
}
console.log('Unique native portraits',hashes.size,'covers',Object.values(installed).filter(t=>t.cover).length,'sheets',inputs.length);

const fs=require('node:fs'),assert=require('node:assert/strict');
const raw={};
for(const [phase,dir] of Object.entries({before:'build/court38/control/results',after:'build/cover-chronology/results'})){
 for(const key of fs.readdirSync(dir).filter(f=>f.startsWith('timeline-'))){
  const name=key.replace('timeline-Chronological-cycle-and-fixed-controls-','');
  (raw[name]??={})[phase]=JSON.parse(fs.readFileSync(dir+'/'+key+'/frames.json'));
 }
}
fs.writeFileSync(__dirname+'/frames.json',JSON.stringify(raw)+'\n');
assert.equal(Object.keys(raw).length,6);
for(const [name,{before,after}] of Object.entries(raw)){
 const order=rows=>rows.map(({key,title})=>[key,title]);
 const issues=rows=>rows.filter(r=>r.overflow||r.hidden.length||JSON.stringify(r.controls)!==JSON.stringify(rows[0].controls)).length;
 assert.equal(before.length,41);assert.deepEqual(order(before),order(after));
 console.log(name,before.length,'matched including wrap, geometry or crop mismatches',issues(before),'->',issues(after));
 assert.equal(issues(after),0);
}

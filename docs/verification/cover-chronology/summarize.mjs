import {readdirSync,readFileSync} from 'node:fs';
import assert from 'node:assert/strict';

const dir='build/cover-chronology/results';
const labels=new Map();
const samples=readdirSync(dir).filter(name=>name.startsWith('timeline-')).sort();
assert.equal(samples.length,6);
console.log('Project / language / frames / control rectangles [left, top, width, height] in CSS px');
console.log('Controls in order: heading, title, subtitle, caption, start, sound');
for(const sample of samples){
 const rows=JSON.parse(readFileSync(dir+'/'+sample+'/frames.json','utf8'));
 const lang=sample.includes('zh-Hant')?'zh-Hant':'ja';
 assert.equal(rows.length,41);
 assert.deepEqual(rows[0],rows.at(-1));
 for(const row of rows){
  assert.deepEqual(row.controls,rows[0].controls);
  assert.deepEqual(row.hidden,[]);
  assert.equal(row.overflow,false);
 }
 const order=rows.slice(0,-1).map(({key,title})=>[key,title]);
 if(labels.has(lang))assert.deepEqual(labels.get(lang),order);
 labels.set(lang,order);
 console.log(sample.split('-').slice(-2).join('-'),lang,rows.length,JSON.stringify(rows[0].controls));
}
console.log('\nImage / zh-Hant / ja');
for(const [i,[key,title]] of labels.get('zh-Hant').entries()){
 const [keyJa,titleJa]=labels.get('ja')[i];
 assert.equal(keyJa,key);
 console.log(key,title,titleJa);
}

'use strict';
// Verify the actual router shipped in the split build, not a second copy of its regex.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const site=process.argv[2];
const base='https://example.org/game/';
const file=k=>fs.readFileSync(site+'/'+k,'utf8');
const json=JSON.parse(file('runtime/art.json'));
const data=file('index.html').match(/<script data-art="([^"]+)" src="paths\.js\?v=[a-f0-9]{64}"/)[1];
const window={document:{currentScript:{src:base+'paths.js',dataset:{art:data.replaceAll('&quot;','"')}}}};
vm.runInNewContext(file('paths.js'),{window,URL});
const paths=window.GamePaths;
for(const key of Object.keys(json.files)){
 const group=Object.keys(json.groups).find(k=>key.startsWith('assets/'+k+'/'));
 const target=json.origin+'/v1/'+json.groups[group]+'/'+key;
 assert.equal(paths.asset('/'+key),target);
 assert.equal(paths.asset(key),target);
 assert.equal(paths.isMapArt(new URL(target+'?v=gis')),group.startsWith('map-'));
}
let count=0;
for(const key of Object.keys(JSON.parse(file('runtime/build.json')).files)){
 if(key.startsWith('assets/')){
  count++;
  assert.equal(paths.asset('/'+key),'/game/'+key);
 }
}
console.log('Checked',Object.keys(json.files).length,'CDN and',count,'local asset routes');

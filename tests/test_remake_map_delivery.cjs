'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const config=require('../game/config/art-delivery.json');
const source=fs.readFileSync(__dirname+'/../game/paths.js','utf8');
const host='https://example.org/strategy/';
function router(art){
 const window={document:{currentScript:{src:host+'paths.js?v=test',dataset:{art:JSON.stringify(art)}}}};
 vm.runInNewContext(source,{window,URL});
 return window.GamePaths;
}
const paths=router(config),local=router(),map='assets/map-426/',key=map+'d6/spring/eqc--1-0.webp';
const remote=config.origin+'/v1/'+config.groups['map-426']+'/';
assert.equal(local.asset('/'+key),'/strategy/'+key);
assert.equal(router({...config,origin:'https://untrusted.invalid'}).asset('/'+key),'/strategy/'+key);
assert.equal(paths.asset('/'+key),remote+key);
assert.ok(paths.isMapArt(new URL(remote+key+'?v=hash')));
for(const url of ['https://other.invalid/'+key,remote+'assets/officers/man.webp',remote+map+'normal.webp',
 remote+map+'atlas1/world.webp',remote+map+'a.js',remote.replace('/v1/','/v2/')+key]){
 assert.ok(!paths.isMapArt(new URL(url)));
}
assert.equal(paths.asset('/api/state'),'/api/state');
assert.equal(paths.asset('/assets/map-426/normal.webp'),'/strategy/assets/map-426/normal.webp');
assert.equal(paths.overview(remote+map+'summer/world.webp?v=a',2),'/strategy/'+map+'atlas4/summer/world.webp?v=a');
for(const group of ['event-scenes','officers','court/rulers','frontier','loading/history/4k','map-detail']){
 const name='assets/'+group+'/test.webp';
 assert.equal(paths.asset(name),config.origin+'/v1/'+config.groups[group]+'/'+name);
 assert.equal(paths.asset('/'+name),paths.asset(name));
}
const portrait='assets/officers/historical-lady-qiu.webp';
const split=router({...config,local:[portrait]});
for(const prefix of ['', '/']){
 assert.equal(split.asset(prefix+portrait),'/strategy/'+portrait);
 const existing=prefix+'assets/officers/historical-lady-ding.webp';
 assert.equal(split.asset(existing),paths.asset(existing));
}
console.log('CDN map and character paths, bounded remote texture admission and local fallback OK');

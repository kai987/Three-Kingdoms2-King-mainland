// Off-clock verification for a native engine response, using the actual tab view cache.
const readline=require('node:readline'),{createHash}=require('node:crypto');
const cache=require('../../../game/view-cache.js').create();
const lines=readline.createInterface({input:process.stdin});
lines.on('line',line=>{
 const value=cache.hydrate(JSON.parse(line));
 const sorted=JSON.stringify(value,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
  ?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 console.log(JSON.stringify({known:cache.token(true),view:createHash('sha256').update(sorted).digest('hex'),revision:value.revision}));
});

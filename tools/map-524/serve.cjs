'use strict';
// Only expose the paired pictures and the game renderer, on loopback.
const fs=require('node:fs'),http=require('node:http');
const root='docs/verification/',manifest=root+'map-524/results.json';
const files=new Map([['/','tools/map-524/review.html'],['/results.json',manifest],['/openings.json',root+'map-523/openings.json']]);
for(const name of ['portraits.css','portraits.js','court-rulers.js','officer-paintings.js'])files.set('/'+name,'game/'+name);
for(const {path,original,year} of JSON.parse(fs.readFileSync(manifest))){
 for(const key of [path,original]){
  if(!/^\/assets\/(officers|court\/rulers(?:\/imperial)?)(?:\/later)?\/[\w-]+\.webp$/.test(key))throw Error(key);
  files.set(key,'game'+key);
 }
 if(!year)files.set('/old'+original,'build/m524/old/game'+original);
}
const types={html:'text/html;charset=utf-8',js:'text/javascript',webp:'image/webp',css:'text/css',json:'application/json'};
http.createServer((req,res)=>{
 const file=files.get(req.url.split('?')[0]);
 if(!file||!['HEAD','GET'].includes(req.method)||!fs.existsSync(file)){
  res.writeHead(req.url==='/favicon.ico'?204:404);res.end();return;
 }
 res.writeHead(200,{'Content-Type':types[file.split('.').pop()],'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});
 if(req.method==='HEAD')res.end();
 else fs.createReadStream(file).on('error',()=>res.destroy()).pipe(res);
}).listen(9002,'127.0.0.1',()=>console.log('http://127.0.0.1:9002/'));

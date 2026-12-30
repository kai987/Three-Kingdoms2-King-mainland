'use strict';
// Loopback proof: serve only the checked, read-only roster files and this viewer.
const fs=require('node:fs'),http=require('node:http'),path=require('node:path');
const d='docs/verification/map-522/';
const file=new Map([['/',path.join(__dirname,'review.html')],['/review.json',d+'gallery.json'],['/review.csv',d+'review.csv']]);
for(const p of ['portraits.js','officer-paintings.js','court-rulers.js','portraits.css'])file.set('/'+p,'game/'+p);
for(const r of fs.readFileSync(d+'baseline.jsonl','utf8').trim().split('\n').map(JSON.parse)){
 if(!/^\/assets\/(officers|court\/rulers(?:\/imperial)?)\/[\w-]+\.webp$/.test(r.path))throw Error(r.path);
 file.set(r.path,'game'+r.path);
 file.set('/old'+r.path,'build/m522/old/game'+r.path);
 if([33,42,600,608].includes(r.num))file.set('/519'+r.path,'build/m520/old/game'+r.path);
}
const mime={'.csv':'text/csv;charset=utf-8','.html':'text/html;charset=utf-8','.css':'text/css','.js':'text/javascript','.json':'application/json;charset=utf-8','.webp':'image/webp'};
http.createServer((req,res)=>{
 const uri=req.url.split('?')[0],src=file.get(uri);
 if(!src||!['GET','HEAD'].includes(req.method)){res.writeHead(uri==='/favicon.ico'?204:404);res.end();return}
 fs.stat(src,(err,s)=>{
  if(err||!s.isFile()){res.writeHead(404);res.end();return}
  res.writeHead(200,{'Content-Type':mime[path.extname(src)],'Content-Length':s.size,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});
  if(req.method==='HEAD')return res.end();
  fs.createReadStream(src).on('error',()=>res.destroy()).pipe(res);
 });
}).listen(8998,'127.0.0.1',()=>console.log('http://127.0.0.1:8998/'));

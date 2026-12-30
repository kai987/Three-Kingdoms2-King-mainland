// Serve a fixed list of local study files. No uploads or directory listings.
'use strict';
const http=require('node:http'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const port=Number(process.env.PORT||8967),lan=process.env.LAN;
const site=path.resolve('build/m415/public');
const mime={html:'text/html; charset=utf-8',css:'text/css',js:'text/javascript',json:'application/json',
 geojson:'application/geo+json',bin:'application/octet-stream',gpkg:'application/geopackage+sqlite3'};
const pages=new Set(['index.html','atlas.css','atlas.js','base.css']);
const data=new Set(['han','d22'].flatMap(name=>['bin','json','geojson'].map(ext=>name+'.'+ext)));
data.add('survey-208.gpkg');
const active=()=>os.networkInterfaces().en0?.some(n=>n.address===lan&&n.netmask==='255.255.255.0');
function serve(host){
 const server=http.createServer((req,res)=>{
  const fail=code=>{res.writeHead(code);res.end()};
  if(host===lan&&(!active()||!req.socket.remoteAddress?.startsWith(lan.substring(0,lan.lastIndexOf('.')+1))))return fail(403);
  if(req.headers.host!==host+':'+port)return fail(403);
  if(!['HEAD','GET'].includes(req.method))return fail(405);
  let name=req.url.split('?')[0].slice(1)||'index.html';
  if(name==='favicon.ico')return fail(204);
  if(!pages.has(name)&&!data.has(name))return fail(404);
  const file=name==='base.css'?path.resolve('tools/map-413/atlas.css'):path.join(pages.has(name)?__dirname:site,name);
  if(!fs.existsSync(file)||fs.realpathSync(file)!==file)return fail(404);
  const headers={'Content-Type':mime[name.split('.').pop()],'Content-Length':fs.statSync(file).size,
   'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"};
  res.writeHead(200,headers);
  if(req.method==='HEAD')return res.end();
  const read=fs.createReadStream(file);
  read.on('error',()=>res.destroy());res.on('close',()=>read.destroy());read.pipe(res);
 });
 server.listen(port,host,()=>console.log('http://'+host+':'+port+'/'));
 if(host===lan)setInterval(()=>{if(!active())server.close()},30000).unref();
}
serve('127.0.0.1');
if(lan&&/^192\.168\.\d+\.\d+$/.test(lan)&&active())serve(lan);

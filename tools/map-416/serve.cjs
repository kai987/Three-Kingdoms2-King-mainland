// Serve a fixed list of local study files. No uploads or directory listings.
'use strict';
const http=require('node:http'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const port=Number(process.env.PORT||8968),lan=process.env.LAN;
const site=path.resolve('build/m416/public');
const mime={html:'text/html; charset=utf-8',css:'text/css',js:'text/javascript',json:'application/json',
 geojson:'application/geo+json',bin:'application/octet-stream',gpkg:'application/geopackage+sqlite3',webp:'image/webp',tif:'image/tiff'};
const files=new Map();
function allow(dir,names){
 for(const name of names.split(' '))files.set(name,path.resolve(dir,name));
}
allow(__dirname,'index.html atlas.css atlas.js');
allow(site,'atlas.json han.bin d22.bin additions.geojson');
const delta=path.resolve('build/m417/public');
if(fs.existsSync(path.join(delta,'connections.geojson')))allow(delta,'atlas.json connections.geojson');
const coast=path.resolve('build/m418/public');
if(fs.existsSync(path.join(coast,'bohai.geojson')))allow(coast,'atlas.json bohai.geojson roads.geojson');
const survey=path.resolve('build/m419/public');
if(fs.existsSync(path.join(survey,'survey419.geojson')))allow(survey,'atlas.json survey419.geojson');
const xinhe=path.resolve('build/m420/public');
if(fs.existsSync(path.join(xinhe,'xinhe.geojson')))allow(xinhe,'atlas.json xinhe.geojson');
const national=path.resolve('build/m421/public');
if(fs.existsSync(path.join(national,'national.json'))){
 allow('tools/map-421','national.js');
 allow(national,'national.json national.tif national.gpkg overview.bin');
 for(const k of fs.readdirSync(national))if(/^[B-E][1-4](-[1-4])?\.bin$/.test(k))allow(national,k);
}
const hydro=path.resolve('build/m422/public');
if(fs.existsSync(path.join(hydro,'water208.json'))){
 allow('tools/map-422','water.js');
 allow(hydro,'water208.json water208.gpkg water208.geojson');
}
const survey423=path.resolve('build/m423/public');
if(fs.existsSync(path.join(survey423,'national.json'))){
 for(const file of ['atlas.json','national.json','national.gpkg','national.tif','overview.bin','D2-4.bin','E1.bin']){
  if(fs.existsSync(path.join(survey423,file)))allow(survey423,file);
 }
}
const survey425=path.resolve('build/m425/public');
const current=fs.existsSync(path.join(survey425,'national.json'));
const nationwide=current?survey425:path.resolve('build/m424/public');
if(current)allow(survey425,'banks425.geojson');
if(fs.existsSync(path.join(nationwide,'national.json'))){
 allow(nationwide,'national.json national.gpkg national.tif water208.json water208.geojson water208.gpkg');
 for(const file of fs.readdirSync(nationwide)){
  if(/^(added-)?(overview|[B-E][1-4](-[1-4])?)\.bin$/.test(file))allow(nationwide,file);
 }
}
allow('game/assets','map-wide.webp map-d22-412.webp');
allow('build/m410/public','layers.bin d22-terrain.tif d22-forms.tif d22-water.tif sites.geojson');
allow('build/m411/public','history.geojson d22-208.gpkg');
allow('build/m415/public','survey-208.gpkg han.geojson d22.geojson');
for(const version of [413,414])for(const key of ['han','d22'])
 files.set(key+'-'+version+'.geojson',path.resolve('build/m'+version+'/public/'+key+'.geojson'));
const extended=path.resolve('build/m426/public');
if(fs.existsSync(path.join(extended,'world.json'))){
 allow(extended,'world.json world.bin world.gpkg');
 for(const file of fs.readdirSync(extended))if(/^[A-F][1-6]\.bin$/.test(file))allow(extended,file);
}
// The game survey must replace all three current views together. Keep the
// earlier regional studies available under their historical file names.
const synced=path.resolve('build/m502/public');
const stamp=path.join(synced,'survey.json');
if(fs.existsSync(stamp)){
 const info=JSON.parse(fs.readFileSync(stamp,'utf8'));
 const {createHash}=require('node:crypto');
 for(const [key,file] of [['game','game/map-gis-data.js'],['overview','game/assets/map-426/world.webp']]){
  if(createHash('sha256').update(fs.readFileSync(file)).digest('hex')!==info[key])
   throw Error('GIS 与实机版本不一致，请执行 tools/map-502/sync.sh');
 }
 allow('tools/map-421','national.js');
 allow('tools/map-422','water.js');
 allow(synced,'survey.json national.json national.tif national.gpkg world.json world.gpkg water208.json water208.gpkg water208.geojson banks.geojson');
 for(const key of [...files.keys()])if(key.startsWith('added-')||key==='banks425.geojson')files.delete(key);
 for(const file of fs.readdirSync(synced)){
  if(/^(added-)?(overview|world|[A-F][1-6](-[1-4])?)\.bin$/.test(file))allow(synced,file);
 }
}
const active=()=>os.networkInterfaces().en0?.some(n=>n.address===lan&&n.netmask==='255.255.255.0');
function serve(host){
 const server=http.createServer((req,res)=>{
  const fail=code=>{res.writeHead(code);res.end()};
  if(host===lan&&(!active()||!req.socket.remoteAddress?.startsWith(lan.substring(0,lan.lastIndexOf('.')+1))))return fail(403);
  if(req.headers.host!==host+':'+port)return fail(403);
  if(!['HEAD','GET'].includes(req.method))return fail(405);
  let name=req.url.split('?')[0].slice(1)||'index.html';
  if(name==='favicon.ico')return fail(204);
  const file=files.get(name);
  if(!file)return fail(404);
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

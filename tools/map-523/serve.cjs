'use strict';
// Read-only gallery. Only original files named by the audited roster can be served.
const fs = require('node:fs'), http = require('node:http');
const d = 'docs/verification/map-523/';
const read = name => fs.readFileSync(d + name,'utf8').trim();
const files = new Map();
const rows = read('people.jsonl').split('\n').map(line => {
  const {n, name, path, opens, focus, flips, hashes, years} = JSON.parse(line);
  if (!/^\/assets\/(officers|court\/rulers(?:\/imperial)?)\/[\w-]+\.webp$/.test(path)) throw Error(path);
  for(const v of [516,517,518,519,520,522]){
    files.set('/'+v+'/'+n+'.webp',(v===522?'game':'build/m'+(v===520?522:v+1)+'/old/game')+path);
  }
  return {n,name,opens,focus,flips,years,same:hashes[4]===hashes[5]};
});
const notes = read('notes.tsv').split('\n').slice(1).map(line => {
  const [group,num,name,ref,note] = line.split('\t');
  if (rows[num].name!==name) throw Error(name);
  Object.assign(rows[num],{group,ref,note});
  return rows[num];
});
const data = Buffer.from(JSON.stringify({rows,order:notes.map(r=>r.n),audit:JSON.parse(read('simulation.json'))}));
http.createServer((req,res) => {
  const url=req.url.split('?')[0], file=files.get(url);
  if(!['GET','HEAD'].includes(req.method)||(!file && !['/','/data'].includes(url))){
    res.writeHead(url==='/favicon.ico'?204:404);return res.end();
  }
  if(file && !fs.existsSync(file)){res.writeHead(404);return res.end()}
  res.writeHead(200,{'Content-Type':file?'image/webp':url==='/data'?'application/json':'text/html;charset=utf-8',
    'Cache-Control':file?'private, max-age=300':'no-store','X-Content-Type-Options':'nosniff'});
  if(req.method==='HEAD')return res.end();
  if(url==='/data')return res.end(data);
  fs.createReadStream(file||__dirname+'/review.html').on('error',()=>res.destroy()).pipe(res);
}).listen(9000,'127.0.0.1',()=>console.log('http://127.0.0.1:9000/'));

// Local-only before/after comparison. No filesystem access outside the allowlist.
const fs=require('node:fs'),http=require('node:http'),path=require('node:path');
const revision=[518,519,520].includes(Number(process.env.TK2_PORTRAITS))?Number(process.env.TK2_PORTRAITS):517;
const d='docs/verification/map-'+revision+'/',b='build/m'+revision+'/';
const data=name=>fs.readFileSync(d+name+'.jsonl','utf8').trim().split('\n').map(JSON.parse);
const files=new Map([['/',path.join(__dirname,'gallery.html')]]);
if(revision===520)files.set('/pairs.json',d+'pairs.json');
const base=data('baseline');
for(const p of base){
 files.set(p.path,'game'+p.path);
 files.set('/old'+p.path,b+'old/game'+p.path);
}
for(const k of ['court-rulers.js','officer-paintings.js','portraits.css','portraits.js'])files.set('/'+k,'game/'+k);
const list=data('selection').map(({num,id,name,zone,key})=>{
 if(revision>=518)return {revision,num,id,name,zone,old:base[num].zone,wasFlipped:base[num].flip,changed:key!=='old',
  women:['women','additional'].includes(base[num].review)};
 const pair=base[num].pose.filter(Boolean),mean=i=>pair.reduce((s,p)=>s+p[i],0)/pair.length;
 const x=mean(0),y=mean(1);
 return {num,id,name,zone,old:4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10))};
});
http.createServer((req,res)=>{
 const file=new URL(req.url,'http://127.0.0.1/').pathname;
 if(file==='/people'){res.writeHead(200,{'Content-Type':'application/json;charset=utf-8'});return res.end(JSON.stringify(list))}
 const src=files.get(file);
 if(!src){res.writeHead(file==='/favicon.ico'?204:404);return res.end()}
 const mime={'.html':'text/html','.webp':'image/webp','.js':'text/javascript','.css':'text/css','.json':'application/json'}[path.extname(src)];
 res.writeHead(200,{'Content-Type':mime+'; charset=utf-8','X-Content-Type-Options':'nosniff','Cache-Control':'no-store'});
 fs.createReadStream(src).on('error',()=>res.destroy()).pipe(res)
}).listen(8988+2*(revision-517),'127.0.0.1',function(){console.log('http://127.0.0.1:'+this.address().port+'/')});

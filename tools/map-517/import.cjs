// Slice complete AI-painted sheets at measured tile boundaries; never warp a face.
const sharp=require('sharp'),fs=require('fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const revision=[518,519,520].includes(Number(process.env.TK2_PORTRAITS))?Number(process.env.TK2_PORTRAITS):517;
const d='docs/verification/map-'+revision+'/', b='build/m'+revision+'/';
const plan=JSON.parse(fs.readFileSync(d+'sheets.json'));
const base=fs.readFileSync(d+'baseline.jsonl','utf8').trim().split('\n').map(JSON.parse);
const hash=buf=>crypto.createHash('sha256').update(buf).digest('hex');
function cuts(data,w,n,v){
 const edges=[0],strength=[];
 for(let i=1;i<n;i++){
  let peak=-1,pos=-1;
  for(let k=Math.floor((i-.17)*w/n);k<(i+.17)*w/n;k++){
   let e=0;
   for(let j=0;j<w;j++){
    const p=(v?j*w+k:k*w+j)*3;
    for(let c=0;c<3;c++)e+=Math.abs(data[p+c]-data[p+c-(v?3:w*3)]);
   }
   if(e>peak){peak=e;pos=k}
  }
  edges.push(pos);strength.push(Math.round(peak/(3*w)));
 }
 return {edges:[...edges,w],strength};
}
(async()=>{
for(const key of Object.keys(plan)){
 const file=b+'raw/'+key+'.png', meta=b+'meta/'+key+'.json';
 if(!fs.existsSync(file))continue;
 const bytes=fs.readFileSync(file),sha=hash(bytes);
 if(fs.existsSync(meta)&&JSON.parse(fs.readFileSync(meta)).sha===sha)continue;
 const {ids,n}=plan[key],{data,info}=await sharp(bytes).removeAlpha().toColourspace('srgb').raw().toBuffer({resolveWithObject:true}),w=info.width;
 assert.equal(info.height,w);
 const x=cuts(data,w,n,true),y=cuts(data,w,n,false),strength=Math.min(...x.strength,...y.strength);
 console.log(key,w,strength,x.edges.join(','),y.edges.join(','));
 const tiles=[];
 for(let i=0;i<ids.length;i++){
  const r=Math.floor(i/n),c=i%n,width=x.edges[c+1]-x.edges[c],height=y.edges[r+1]-y.edges[r];
  const side=Math.min(width,height)-8,num=ids[i];
  const left=x.edges[c]+Math.floor((width-side)/2),top=y.edges[r]+Math.floor((height-side)/2);
  assert(side>=160&&Number.isInteger(num));
  const result=await sharp(data,{raw:{width:w,height:w,channels:3}}).extract({left,top,width:side,height:side}).webp({quality:95,effort:5,smartSubsample:true}).toBuffer();
  const path=b+'tiles/'+key+'-'+num+'.webp';
  fs.writeFileSync(path,result);tiles.push({num,id:base[num].id,side,path,hash:hash(result)});
 }
 fs.writeFileSync(meta,JSON.stringify({key,sha,x,y,tiles},null,1)+'\n');
}
})().catch(e=>{console.error(e);process.exitCode=1})

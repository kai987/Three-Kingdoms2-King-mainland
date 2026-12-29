// Read-only comparison sheets. Direction matching here never changes the assets.
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict');
const {cards,pairs}=require('../../docs/verification/art55/scan.json'),base=require('../../docs/verification/art37/base.json');
const root='build/art55/',cache=new Map();
async function mini(i,w,face) {
 const key=i+':'+w+':'+face;
 if(!cache.has(key)){
  const f=sharp(root+'old/'+i+'.webp'),{width:s}=await f.metadata();
  if(face){
   const [,x,y,z,yaw]=cards[i],width=Math.round(z*s);
   f.extract({left:Math.min(s-width,Math.round(x*s)),top:Math.min(s-width,Math.round(y*s)),width,height:width});
   if(yaw<0)f.flop();
  }else if(base[i].mirror)f.flop();
  cache.set(key,await f.resize(w).png().toBuffer());
 }
 return cache.get(key);
}
async function board(nums,key,cols,w,face){
 const layers=[],step=2*w+7,rows=Math.ceil(nums.length/cols),W=cols*step,H=rows*(w+4);
 let labels='';
 for(const [idx,n] of nums.entries()){
  const [,i,j]=pairs[n-1],x=idx%cols*step,y=Math.floor(idx/cols)*(w+4);
  for(const [c,id] of [i,j].entries())layers.push({input:await mini(id,w,face),top:y,left:x+c*w});
  const label=face&&key.startsWith('p')?String((n-1)%100+1):String(n);
  labels+='<rect x="'+x+'" y="'+y+'" width="'+(label.length*7+2)+'" height="12" fill="#14211e"/><text x="'+(x+1)+'" y="'+(y+10)+'" font-size="11" font-family="monospace" fill="#ffefbf">'+label+'</text>';
 }
 layers.push({input:Buffer.from('<svg width="'+W+'" height="'+H+'">'+labels+'</svg>'),left:0,top:0});
 await sharp({create:{width:W,height:H,channels:3,background:'#0e1e23'}}).composite(layers).jpeg({quality:95,chromaSubsampling:'4:4:4'}).toFile(root+'see/'+key+'.jpg');
}
async function main(){
 fs.mkdirSync(root+"see",{recursive:true});
 if(process.argv[2]==='tight'){const nums=require('../../docs/verification/art55/tight.json');for(let i=0;i<nums.length;i+=40)await board(nums.slice(i,i+40),'t'+i/40,5,133,true);return}
 if(process.argv[2]){
  const nums=JSON.parse(fs.readFileSync(process.argv[2]));
  for(let i=0;i<nums.length;i+=60)await board(nums.slice(i,i+60),'again'+(i/60),6,106,false);
 }else for(let i=0;i<pairs.length;i+=100)await board(pairs.slice(i,i+100).map((_,j)=>i+j+1),'p'+i/100,10,68,true);
}
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1});

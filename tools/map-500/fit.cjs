// Test the actual alpha footprint against the local wet mask. Scale the art,
// never the registered position, until opaque wall and roof pixels fit.
const sharp=require('sharp');
module.exports=async function fit(atlas,wet){
 for(const node of atlas.cities){
  node.tier=node.width>90?'large':'normal';
  const {data,info:{width:w,height:h}}=await sharp('game/assets/map-426/'+node.tier+'.webp')
    .ensureAlpha().raw().toBuffer({resolveWithObject:true});
  function overlaps(size){
   let count=0;
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    if(data[(w*j+i)*4+3]<128)continue;
    const u=((i+.5)/w-.5)*size,v=(.71*(j+.5)/h-.41)*size;
    const k=Math.floor(node.p[0]+.97*u-.24*v)+1536*Math.floor(node.p[1]+.095*u+.96*v);
    if(wet[k>>3]&(1<<(k&7)))count++;
   }
   return count;
  }
  const initial=node.width;
  while(node.width>=54 && overlaps(node.width))node.width-=2;
  if(node.width<54)throw Error('Insufficient bank at '+node.id);
  console.log(node.id,initial,'->',node.width,'wet pixels',overlaps(node.width));
 }
};

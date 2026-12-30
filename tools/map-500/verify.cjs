const assert=require('node:assert/strict'),sharp=require('sharp'),crypto=require('node:crypto');
(async()=>{
 const seen=new Set();
 for(const key of ['jiangling','mobei','ganges']){
  const {data,info}=await sharp('build/m500/site/'+key+'.webp').removeAlpha().raw().toBuffer({resolveWithObject:true});
  assert.deepEqual([info.width,info.height,info.channels],[1536,1024,3]);
  for(let y=0;y<1024;y+=128)for(let x=0;x<1536;x+=128){
   const hashes=[];
   for(const dx of [-1,1])for(const dy of [-1,1]){
    const block=Buffer.alloc(128*128*3);
    for(let j=0;j<128;j++)for(let i=0;i<128;i++){
     const q=3*((y+(dy===1?j:127-j))*1536+x+(dx===1?i:127-i));
     block.writeUIntBE(data.readUIntBE(q,3),3*(128*j+i),3);
    }
    hashes.push(crypto.createHash('sha256').update(block).digest('hex'));
   }
   const h=hashes.sort()[0];assert(!seen.has(h));seen.add(h);
  }
  console.log(key,info.width,info.height,'96 distinct 128px blocks incl. x/y reflections.');
 }
 assert.equal(seen.size,288);
})().catch(e=>{console.error(e);process.exit(1)});

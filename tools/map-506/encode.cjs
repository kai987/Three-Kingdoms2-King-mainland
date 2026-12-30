'use strict';
const {encode}=require('../map-500-world/encode.cjs');
(async()=>{
 for(const name of ['autumn','spring','summer','winter']){
  await encode('build/m506/'+name+'/');
  console.log(name,'144 panels and overview');
 }
})().catch(e=>{console.error(e);process.exitCode=1});

class Profile{
 onTestEnd(test,result){
  const bucket={},locations={};
  for(const s of result.steps){
   const key=s.category==='hook'?'hook':s.title.split(' ').slice(0,2).join(' ').slice(0,36);
   for(const [out,k] of [[bucket,key],[locations,s.location?.line+':'+key]]){
    if(!out[k])out[k]=[0,0];out[k][0]++;out[k][1]+=s.duration;
   }
  }
  const top=o=>Object.entries(o).sort((a,b)=>b[1][1]-a[1][1]).slice(0,14)
  console.log(JSON.stringify({name:test.title,status:result.status,ms:result.duration,categories:top(bucket),locations:top(locations),errors:result.errors.map(e=>e.message?.slice(0,230))}))
 }
}
module.exports=Profile;

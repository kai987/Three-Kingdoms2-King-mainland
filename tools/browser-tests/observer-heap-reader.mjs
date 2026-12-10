// V8 bytes in the page and its dedicated simulation worker, excluding linear WASM capacity.
export async function heapReader(page, cdp, worker) {
  const renderer = await page.context().newCDPSession(page);
  const {targetInfos} = await cdp.send('Target.getTargets');
  const target = targetInfos.find(target=>target.type==='worker' && target.url===worker.url());
  if(!target) throw Error('Observer worker isolate unavailable');
  const {sessionId} = await cdp.send('Target.attachToTarget',{targetId:target.targetId});
  let messageId = 0;
  function workerHeap() {
    const id = ++messageId;
    return new Promise((resolve,reject)=>{
      const receive = event=>{
        if(event.sessionId!==sessionId) return;
        const reply=JSON.parse(event.message);
        if(reply.id!==id) return;
        cdp.off('Target.receivedMessageFromTarget',receive);
        if(reply.error) reject(Error(reply.error.message));
        else resolve(reply.result.usedSize);
      };
      cdp.on('Target.receivedMessageFromTarget',receive);
      cdp.send('Target.sendMessageToTarget',{sessionId,message:JSON.stringify({id,method:'Runtime.getHeapUsage'})})
        .catch(err=>{cdp.off('Target.receivedMessageFromTarget',receive);reject(err);});
    });
  }
  return async()=>({
    jsMainUsed:(await renderer.send('Runtime.getHeapUsage')).usedSize,
    jsWorkerUsed:await workerHeap(),
  });
}

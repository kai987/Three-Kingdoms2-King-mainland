// Test-worker component. Views borrow two Python arrays for this synchronous call.
self.priceProcurementBatch = (request, reply) => {
  const probe = self.supplyComponentTimes;
  const began = probe ? performance.now() : 0;
  const input = request.getBuffer('i32');
  let output;
  try {
    output = reply.getBuffer('i32');
    const data = input.data, out = output.data;
    const acquired = probe ? performance.now() : 0;
    if (probe) probe.acquire += acquired-began;
    let writeTime = 0;
    let cursor = 0, result = 0;
    while (cursor < data.length) {
      const [need, amount, capPolicy, room, rations, rationStock, physical, buy, ref, meals, weightCount, risks] =
        data.subarray(cursor, cursor + 12);
      cursor += 12;
      const rates = cursor, hazards = cursor + Math.max(0, weightCount);
      cursor = hazards + 2 * risks;
      const cap = Math.min(amount, capPolicy, room, physical < 0 ? amount : physical - rations);
      function delivered(load) {
        if (weightCount < 0) return 0;
        let carry = 0;
        for (let i = rates; i < hazards; i++) {
          const numerator = load * data[i] + carry;
          if (!Number.isSafeInteger(numerator)) throw Error('Unsafe cargo product');
          const loss = Math.floor(numerator / 10000000);
          carry = numerator % 10000000;
          load -= Math.min(load, loss);
        }
        for (let i = hazards; i < cursor; i+=2) load = Math.floor(load * data[i] / data[i+1]);
        return load;
      }
      let reason = 0, cargo = 0, net = 0, gold = 0, cost = 0;
      if (rations > rationStock) reason = 1;
      else if (cap <= 0) reason = 2;
      else {
        if (need > 0) {
          cargo = cap;
          net = delivered(cap);
          if (net >= need && need < cap) {
            let low = need, high = cap;
            while (low < high) {
              const mid = Math.floor((low+high)/2);
              if (delivered(mid) >= need) high = mid;
              else low = mid + 1;
            }
            cargo = low; net = delivered(cargo);
          }
        }
        if (!net) reason = 3;
        else {
          gold = Math.ceil(cargo * buy / 1000);
          cost = Math.floor(((gold * 1000 + meals * ref)*100 + Math.floor(net/2))/net);
        }
      }
      const writeStart = probe ? performance.now() : 0;
      out.set([reason, cargo, net, gold, cost], result);
      if (probe) writeTime += performance.now()-writeStart;
      result += 5;
    }
    if (probe) {
      probe.compute += performance.now()-acquired-writeTime;
      probe.write += writeTime;
      probe.calls++;
    }
    if (result !== out.length || cursor !== data.length) throw Error('Supply packet size mismatch');
  } finally {
    const releaseStart = probe ? performance.now() : 0;
    output?.release();
    input.release();
    if (probe) probe.release += performance.now()-releaseStart;
  }
};

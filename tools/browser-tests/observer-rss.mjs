// Attribute one process-group RSS observation. Role totals must come from the
// same sample. Summing each role's own maximum would inflate the group peak.
export function roleSample(processInfo, output) {
  const roles = new Map();
  for (const {id, type} of processInfo) {
    if (id <= 0) continue;
    if (!Number.isSafeInteger(id) || roles.has(id) || !type) throw Error('Invalid Chromium process list');
    roles.set(id, type);
  }
  const byType = Object.create(null);
  let bytes = 0;
  for (const line of output.trim().split(/\r?\n/)) {
    const match = /^\s*(\d+)\s+(\d+)\s*$/.exec(line);
    if (!match) throw Error('Expected PID and RSS in KiB');
    const id = Number(match[1]), size = Number(match[2]) * 1024;
    const type = roles.get(id);
    if (!type || !Number.isSafeInteger(size)) throw Error('Unexpected or duplicate process');
    roles.delete(id);
    const current = byType[type] ??= {count: 0, bytes: 0};
    current.count++;
    current.bytes += size;
    bytes += size;
  }
  if (roles.size || !bytes) throw Error('Incomplete Chromium RSS sample');
  return {bytes, byType};
}

const {appendFileSync} = require('node:fs');
const {execFileSync} = require('node:child_process');

// Save the asset paths only. Traces stay local.
module.exports = class {
  onTestEnd(test, result) {
    const file = result.attachments.find(item => item.name === 'trace')?.path;
    if (!file) return;
    const names = execFileSync('unzip', ['-Z1', file], {encoding: 'utf8'}).split('\n');
    for (const name of names.filter(n => n.endsWith('.network'))) {
      const entries = execFileSync('unzip', ['-p', file, name], {encoding: 'utf8', maxBuffer: 128 * 1024 * 1024});
      for (const entry of entries.split('\n').filter(Boolean)) {
        const path = new URL(JSON.parse(entry).snapshot.request.url).pathname;
        if (path.startsWith('/assets/')) appendFileSync(process.env.PATHLOG, path + '\n');
      }
    }
  }
};

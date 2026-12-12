'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');

const roles = [{id: 1,type: 'browser'}, {id: 2,type: 'renderer'}, {id: 3,type: 'renderer'}, {id: 0,type: 'child'}];

test('RSS sums simultaneous samples by process role without publishing process IDs', async () => {
  const {roleSample} = await import('../tools/browser-tests/observer-rss.mjs');
  const first = roleSample(roles,'  3  140\n 1 100\n 2 60\n');
  const second = roleSample(roles,'1 200\n 2 20\n 3 30');
  assert.equal(first.bytes,300 * 1024);
  assert.deepEqual(first.byType.renderer,{count: 2,bytes: 200 * 1024});
  assert.deepEqual(second.byType.browser,{count: 1,bytes: 200 * 1024});
  assert.equal(second.bytes,250 * 1024);
  assert.deepEqual(Object.keys(first).sort(),['byType','bytes']);
});

test('incomplete, duplicated and out-of-scope process readings fail closed', async () => {
  const {roleSample} = await import('../tools/browser-tests/observer-rss.mjs');
  for (const output of ['','1 2\n2 3','1 2\n1 2\n3 4','1 2\n2 3\n4 5','1 x\n2 3\n3 4']) {
    assert.throws(()=>roleSample(roles, output));
  }
  assert.throws(()=>roleSample([...roles,roles[0]], '1 2\n2 3\n3 4'));
});

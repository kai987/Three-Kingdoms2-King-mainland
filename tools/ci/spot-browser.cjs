/* Separate runner for the manual experiment. Never rewrites full coverage. */
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const scopes = require('../browser-tests/scope.cjs');
const shards = require('../browser-tests/case-shards.cjs');

const [project, shard] = process.argv.slice(2);
const plan = JSON.parse(fs.readFileSync(0, 'utf8'));
const all = scopes.loadBrowserScope({planPath: null});
const cases = all.selectedCases.filter(row => plan.browser.includes(row.id));
assert.deepEqual(cases.map(row => row.id).sort(), [...plan.browser].sort());
const bin = shards.partition(cases, project, {count: 2})[Number(shard) - 1];
assert(bin.cases.length > 0);
const openingPlan = {mode: 'scoped', full: false, groups: scopes.CANONICAL_GROUPS,
                     scenario_ids: plan.openings};
fs.writeFileSync(process.env.TK2_TEST_PLAN, JSON.stringify(openingPlan));
const scope = scopes.loadBrowserScope();
const opened = scopes.OPENING_CASES.flatMap(id =>
  scopes.selectOpeningScenarioIds(scope.scenarioIds, scope, id));
assert.deepEqual(opened.sort(), [...plan.openings].sort());
const ids = bin.cases.map(row => row.id);
fs.writeFileSync('build/spot/bin.json', JSON.stringify(ids));
console.log({project, shard, ids, opened});
const result = spawnSync(process.execPath, [
  'tools/browser-tests/node_modules/@playwright/test/cli.js', 'test',
  '--config', 'tools/ci/spot.config.mjs', '--project', project,
  '--workers', '2', '--fully-parallel', '--grep', shards.grep(bin.cases),
  ...process.argv.slice(4)
], {stdio: 'inherit'});
if (result.error) throw result.error;
process.exitCode = result.status ?? 1;

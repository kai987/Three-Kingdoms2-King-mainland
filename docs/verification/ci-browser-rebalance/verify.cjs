/* Apply the real timing verifier using the reviewed weights for each run. */
'use strict';
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {gunzipSync} = require('node:zlib');
const root = '../../../tools/browser-tests/';
const timing = require(root + 'duration-reports.cjs');
const selection = require(root + 'scope.cjs').loadBrowserScope({planPath: ''});
const number = process.argv[2];
assert(['931', '933'].includes(number));
const data = JSON.parse(gunzipSync(readFileSync(__dirname + '/' + number + '.json.gz')));
const baseline = require(root + (number === '931' ? 'case-durations.json' : 'full-case-durations.json'));
const rows = Object.entries(data).filter(([k]) => k.includes('-chromium-shard-')).map(([, v]) => v);
const {summary} = timing.aggregate(rows, selection, data.run.headSha, {baseline});
assert.equal(summary.executions, 168);
assert.equal(summary.selected_cases, 84);
assert.equal(selection.scenarioIds.length, 29);
assert(summary.cases.every(row => row.attempts.length === 1));

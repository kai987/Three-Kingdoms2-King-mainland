/* Recreate full-suite estimates from passing first-attempt case reports. */
'use strict';
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {gunzipSync} = require('node:zlib');
const root = '../../../tools/browser-tests/';
const shards = require(root + 'case-shards.cjs');
const timing = require(root + 'duration-reports.cjs');
const selection = require(root + 'scope.cjs').loadBrowserScope({planPath: ''});
const [file, mode] = process.argv.slice(2);
const data = JSON.parse(gunzipSync(readFileSync(file)));
const previous = require(root + 'case-durations.json');
const ids = [50692076575, 50699087709, 50714173807, 50717609922, 50721590630, 50728526745];
assert.deepEqual(data.map(row => row.run.databaseId), ids);
assert.equal(selection.selectedCases.length, 84);
for (const {run, reports} of data) {
  assert.equal(run.attempt, 1);
  assert.equal(run.conclusion, 'success');
  timing.aggregate(reports, selection, run.headSha, {baseline: previous});
  for (const row of reports.flatMap(r => r.cases)) {
    assert.equal(row.attempts.length, 1);
    assert(row.duration_ms > 0);
  }
}
function median(values) {
  values.sort((a,b) => a-b);
  const k = Math.floor(values.length/2);
  return values.length % 2 ? values[k] : Math.round((values[k-1]+values[k])/2);
}
function times(row, project) {
  return Object.fromEntries(row.reports.filter(r => r.project === project)
    .flatMap(r => r.cases.map(c => [c.id, c.duration_ms])));
}
function fit(rows) {
  const baseline = {schema: previous.schema, source: {}, default_duration_ms: previous.default_duration_ms, projects: {}};
  for (const project of shards.PROJECTS) {
    const costs = rows.map(row => times(row, project));
    baseline.source[project] = {
      run_ids: rows.map(r => r.run.databaseId),
      commits: rows.map(r => r.run.headSha),
      basis: 'Per-device case medians from passing full browser matrices without retries.'
    };
    baseline.projects[project] = Object.fromEntries(Object.keys(costs[0]).sort().map(
      id => [id, median(costs.map(c => c[id]))]));
  }
  return shards.validateBaseline(baseline);
}
function score(held, baseline) {
  return shards.PROJECTS.map(project => {
    const ms = times(held, project);
    const bins = shards.partition(selection.selectedCases, project, {baseline});
    return Math.max(...bins.map(bin => bin.cases.reduce((sum, c) => sum + ms[c.id], 0)));
  });
}
if (mode === 'replay') {
  // Retain each historical case duration, including its original runner noise.
  // This can only predict workload distribution, not actual elapsed time.
  const replay = data.map(held => ({
    run: held.run.number,
    old_peak_ms: score(held, previous),
    held_out_peak_ms: score(held, fit(data.filter(row => row !== held)))
  }));
  console.log(JSON.stringify(replay, null, 2));
} else {
  assert.equal(mode, 'fit');
  console.log(JSON.stringify(fit(data), null, 2));
}

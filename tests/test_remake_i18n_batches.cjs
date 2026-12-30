/* Exercise the real observer callback and dictionaries without a browser or npm. */
'use strict';
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
const base = 'd9c87dcd160e17fa2a1a4258cf5c40ec0118d734';
const rows = 128, inputs = 16000, limit = 12000;

async function measure(source) {
  let deliver, cache, peak = 0, walks = 0;
  const output = createHash('sha256');
  class ObservedMap extends Map {
    set(key, value) {
      super.set(key, value);
      if (typeof key === 'string' && /^(zh-Hant|ja)\0/.test(key)) {
        cache = this;
        peak = Math.max(peak, this.size);
      }
      return this;
    }
  }
  class Element {
    nodeType = 1;
    dataset = {};
    children = [];
    reads = 0;
    textChecks = 0;
    append(node) { this.children.push(node); node.parentElement = this; return node; }
    closest(selector) { if (selector.startsWith('textarea,')) this.textChecks++; return null; }
    getAttribute(key) { if (key === 'title') this.reads++; return this[key] ?? null; }
    setAttribute(key, value) { this[key] = value; }
  }
  const html = new Element();
  const descendants = node => (node.children || []).flatMap(child => [child, ...descendants(child)]);
  const document = {
    documentElement: html, addEventListener() {}, dispatchEvent() {}, querySelectorAll: () => [],
    createTreeWalker(node) {
      walks++;
      const nodes = descendants(node);
      let index = 0;
      return {nextNode() { return this.currentNode = nodes[index++]; }};
    }
  };
  const context = {
    window: {}, document, Map: ObservedMap, localStorage: {getItem() {}, setItem() {}},
    Node: {TEXT_NODE: 3, ELEMENT_NODE: 1}, NodeFilter: {SHOW_ELEMENT: 1, SHOW_TEXT: 4},
    MutationObserver: class { constructor(handler) { deliver = handler; } observe() {} disconnect() {} },
    CustomEvent: class {},
    fetch: async url => ({ok: true, json: () => JSON.parse(fs.readFileSync(path.join(root, 'game', url)))})
  };
  vm.runInNewContext(source, context, {filename: 'game/i18n.js'});
  const api = context.window.GameI18n;
  await api.ready;
  const metrics = {};
  const add = node => ({type: 'childList', addedNodes: [node]});
  const change = target => ({type: target.nodeType === 3 ? 'characterData' : 'attributes', target});
  for (const language of ['zh-Hant', 'ja']) {
    api.setLocale(language);
    const parent = html.append(new Element()), batch = [];
    const ja = language === 'ja';
    for (let i = 0; i < rows; i++) {
      const row = parent.append(new Element());
      row.title = '保存进度';
      const label = row.append({nodeType: 3, data: '关羽'});
      batch.push(add(row), add(label), change(row), change(row), change(label), change(label));
    }
    walks = 0;
    deliver([...batch, add(parent)]);
    metrics[language] = {
      walks, elements: parent.reads + parent.children.reduce((n, child) => n + child.reads, 0),
      texts: parent.children.reduce((n, child) => n + child.textChecks, 0)
    };
    for (const row of parent.children) {
      assert.equal(row.title, ja ? 'セーブ' : '保存進度');
      assert.equal(row.children[0].data, ja ? '関羽' : '關羽');
      output.update(JSON.stringify([row.title, row.children[0].data]));
    }
    const row = parent.children[0], label = row.children[0];
    row.title = '关羽';
    label.data = '保存进度';
    row.reads = row.textChecks = 0;
    walks = 0;
    deliver([change(row), change(label), change(row), change(label)]);
    metrics[language].next = {walks, elements: row.reads, texts: row.textChecks};
    assert.equal(row.title, ja ? '関羽' : '關羽');
    assert.equal(label.data, ja ? 'セーブ' : '保存進度');
    api.setLocale(ja ? 'zh-Hant' : 'ja');
    assert.equal(row.title, ja ? '關羽' : '関羽');
    assert.equal(label.data, ja ? '保存進度' : 'セーブ');
    output.update(JSON.stringify([row.title, label.data]));
    row.title = '保存进度';
    deliver([change(row)]);
    assert.equal(row.title, ja ? '保存進度' : 'セーブ');
    label.data = '关羽';
    deliver([change(label)]);
    assert.equal(label.data, ja ? '關羽' : '関羽');
    html.children.length = 0;
  }
  for (const language of ['zh-Hant', 'ja']) {
    cache.clear();
    peak = 0;
    for (let i = 0; i < inputs; i++) {
      const url = 'https://example.invalid/城/' + i;
      const result = api.t(language === 'ja' ? url : '关羽 ' + i, language);
      assert.equal(result, language === 'ja' ? url : '關羽 ' + i);
      output.update(result + '\n');
    }
    metrics[language].peak = peak;
    assert.equal(api.t(language === 'ja' ? 'https://example.invalid/城/0' : '关羽 0', language),
      language === 'ja' ? 'https://example.invalid/城/0' : '關羽 0');
  }
  assert.equal(api.t('关羽', 'ja'), '関羽');
  metrics.retainedRecentUrl = cache.has('ja\0https://example.invalid/城/' + (inputs - 1));
  api.missing.clear();
  for (let i = 0; i < limit; i++) api.missing.add('龘龘' + i);
  api.t('龘龘新', 'ja');
  assert(api.missing.has('龘龘新'));
  metrics.diagnostics = api.missing.size;
  const title = '測試篇章';
  assert.notEqual(api.t(title, 'ja'), '更新済み');
  api.registerScenarios([{title, title_i18n: {ja: '更新済み'}}]);
  assert.equal(api.missing.size, 0);
  assert.equal(api.t(title, 'ja'), '更新済み');
  return {...metrics, outputSha256: output.digest('hex')};
}

(async () => {
  const candidate = await measure(fs.readFileSync(path.join(root, 'game/i18n.js'), 'utf8'));
  const report = {rows, inputs, candidate};
  if (process.argv.includes('--compare')) {
    report.base = base;
    report.control = await measure(execFileSync('git', ['show', base + ':game/i18n.js'], {cwd: root, encoding: 'utf8'}));
    assert.equal(candidate.outputSha256, report.control.outputSha256);
  }
  console.log(JSON.stringify(report, null, 2));
  for (const language of ['zh-Hant', 'ja']) {
    const counts = candidate[language];
    assert.equal(counts.walks, 1);
    assert.equal(counts.elements, rows + 1);
    assert.equal(counts.texts, rows);
    assert.deepEqual(counts.next, {walks: 0, elements: 1, texts: 1});
    assert.equal(counts.peak, limit);
  }
  assert(candidate.diagnostics <= limit);
  assert(candidate.retainedRecentUrl);
})().catch(error => { console.error(error); process.exitCode = 1; });

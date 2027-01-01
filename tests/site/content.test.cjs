'use strict';
/*
 * The Overview, Questions and Rollout pages are written by hand (site/content.js). This test is their fact check:
 * every conversation, file and page they point at must exist, every number must come from the config, and the copy
 * must keep the page's own rules (no vendor names, no dates in the rollout path, honest labels).
 * Run: node --test tests/site/content.test.cjs
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..', '..');
const C = require(path.join(root, 'site', 'content.js'));
const sandbox = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(root, 'site', 'data.js'), 'utf8'), sandbox);
const D = sandbox.window.SITE_DATA;
const F = C.facts(D);
const caseIds = new Set(D.cases.map((c) => c.id));
const exists = (p) => fs.existsSync(path.join(root, p));
const slug = (id) => id.replace(/_/g, '-');
const PAGES = ['case','fit','value','design','start', 'run', 'rules', 'audit', 'team', 'rollout', 'evals', 'build'];
const AUDIENCES = Object.keys(C.SUBJECTS);

// Every sentence the page can show, with its place, for the text checks.
function allText() {
  const out = [];
  const add = (where, v) => { if (typeof v === 'string') out.push([where, v]); };
  C.AUDIENCES.forEach((a) => { add('audience ' + a.id, a.who); add('audience ' + a.id, a.ask); a.go.forEach((g) => add('audience link', g.label)); });
  C.CONTROLS.forEach((c) => { add('control ' + c.id, c.title); add('control ' + c.id, c.text); add('control link', c.see.label); });
  C.TOUR.forEach((s, i) => { add('tour ' + (i + 1), s.title); add('tour ' + (i + 1), s.why); add('tour ' + (i + 1), s.look); });
  C.QUESTIONS.forEach((q) => { add(q.id, q.q); add(q.id, q.a); add(q.id, q.gap); (q.see || []).forEach((s) => add(q.id, s.label)); (q.read || []).forEach((r) => add(q.id, r.label)); });
  C.PLUGS.forEach((x) => ['part', 'demo', 'prod', 'keeps'].forEach((k) => add('plug ' + x.part, x[k])));
  C.PHASES.forEach((p) => { add('phase ' + p.id, p.name); add('phase ' + p.id, p.goal); p.does.forEach((t) => add('phase ' + p.id, t)); add('phase ' + p.id, p.gate); add('phase ' + p.id, p.have); add('phase ' + p.id, p.need); });
  C.decisions(D).forEach((d) => ['decision', 'setting', 'where', 'owner'].forEach((k) => add('decision', d[k])));
  Object.values(C.STATUS).forEach((s) => { add('status', s.label); add('status', s.help); });
  return out;
}

// A link to a page: {tab, sub}. Returns a problem, or null.
function badLink(l) {
  if (!PAGES.includes(l.tab)) return `unknown page "${l.tab}"`;
  const sub = l.sub || '';
  if (!sub) return null;
  if (l.tab === 'run' || l.tab === 'audit') return caseIds.has(sub.replace(/-/g, '_')) ? null : `no recorded conversation "${sub}"`;
  if (l.tab === 'team') return [...AUDIENCES, 'plugs'].includes(sub) ? null : `unknown questions filter "${sub}"`;
  if (l.tab === 'rollout') return ['path', 'decisions', 'cost'].includes(sub) ? null : `unknown rollout section "${sub}"`;
  if (l.tab === 'start') return ['controls', 'tour', 'audiences'].includes(sub) ? null : `unknown overview section "${sub}"`;
  return `page "${l.tab}" has no sections`;
}

test('every {token} in the copy is a number the config provides', () => {
  for (const [where, text] of allText()) {
    const filled = C.fill(text, F);
    assert.ok(!/[{}]/.test(filled), `${where}: left-over braces in "${filled.slice(0, 80)}"`);
  }
  assert.throws(() => C.fill('{not_a_fact}', F), /unknown token/);
});

test('the numbers in the copy are the config values', () => {
  const R = D.config.policy.refund;
  assert.equal(F.refund_window, R.window_days);
  assert.equal(F.self_cap, '$' + R.self_service_cap_usd.toLocaleString('en-US'));
  assert.equal(F.evals, D.cases.length);
  assert.equal(F.unit_tests, D.meta.unit_tests);
  assert.equal(F.roles, Object.keys(D.config.roles).length);
  const d = C.decisions(D);
  assert.equal(d[0].setting, `${R.window_days} days`);
  assert.ok(d.some((x) => x.setting.includes(String(D.config.policy.budgets.max_turns))));
  const filled = C.fill(C.CONTROLS.find((c) => c.id === 'money').text, F);
  for (const n of [R.window_days, R.max_refunds_per_customer_per_30_days]) assert.ok(filled.includes(String(n)));
});

test('every recorded conversation the copy mentions exists', () => {
  const ids = [];
  C.QUESTIONS.forEach((q) => (q.see || []).forEach((s) => { if (s.case) ids.push(s.case); }));
  const missing = ids.filter((id) => !caseIds.has(id));
  assert.deepEqual(missing, []);
  assert.ok(ids.length >= 15, 'the questions should lean on the recordings');
});

test('every link to a page or a section of a page goes somewhere', () => {
  const links = [];
  C.AUDIENCES.forEach((a) => a.go.forEach((g) => links.push([a.id, g])));
  C.CONTROLS.forEach((c) => links.push([c.id, c.see]));
  C.TOUR.forEach((s, i) => links.push(['tour ' + (i + 1), s.go]));
  C.QUESTIONS.forEach((q) => (q.see || []).forEach((s) => { if (s.tab) links.push([q.id, s]); }));
  const bad = links.map(([where, l]) => [where, badLink(l)]).filter(([, b]) => b);
  assert.deepEqual(bad, []);
});

test('every file the copy points at is in the repository', () => {
  const files = [];
  C.QUESTIONS.forEach((q) => (q.read || []).forEach((r) => files.push(r.path)));
  C.PLUGS.forEach((x) => files.push(x.file));
  const missing = files.filter((f) => !exists(f));
  assert.deepEqual(missing, []);
});

test('each outside system is listed once, with what stays the same', () => {
  const parts = C.PLUGS.map((x) => x.part);
  assert.equal(new Set(parts).size, parts.length);
  C.PLUGS.forEach((x) => { assert.ok(x.demo && x.prod && x.keeps && x.file, x.part); });
  assert.ok(C.PLUGS.length >= 8, 'at least the eight seams in the design walkthrough');
});

test('the questions are complete and labelled honestly', () => {
  const ids = C.QUESTIONS.map((q) => q.id);
  assert.equal(new Set(ids).size, ids.length);
  for (const a of AUDIENCES) {
    const n = C.QUESTIONS.filter((q) => q.audience === a).length;
    assert.ok(n >= 3 && n <= 5, `${a} has ${n} questions`);
  }
  for (const q of C.QUESTIONS) {
    assert.ok(AUDIENCES.includes(q.audience), q.id);
    assert.ok(C.STATUS[q.status], q.id + ' has an unknown status');
    assert.ok(q.q.endsWith('?'), q.id + ' is not a question');
    const words = C.fill(q.a, F).split(/\s+/).length;
    assert.ok(words >= 20 && words <= 75, `${q.id} answer is ${words} words`);
    assert.ok((q.see || []).length + (q.read || []).length >= 1, q.id + ' has no proof to open');
    // Anything that is a simple method or not built must say so.
    if (q.status !== 'built') assert.ok(q.gap, q.id + ' needs a "not covered" line');
  }
  assert.ok(C.QUESTIONS.some((q) => q.status === 'basic') && C.QUESTIONS.some((q) => q.gap), 'some answers must admit a limit');
});

test('the tour has five stops and none leaves the site', () => {
  assert.equal(C.TOUR.length, 5);
  C.TOUR.forEach((s) => { assert.ok(s.title && s.why && s.look); });
});

test('the rollout path has gates, says what exists and what does not, and sets no dates', () => {
  assert.equal(C.PHASES.length, 5);
  for (const p of C.PHASES) {
    assert.ok(p.name, p.id + ' has no name');
    for (const k of ['goal', 'gate', 'have', 'need']) assert.ok(p[k] && p[k].length > 10, `${p.id}.${k}`);
    assert.ok(p.does.length >= 3, p.id);
    const text = [p.goal, p.gate, ...p.does].join(' ');
    assert.ok(!/\b\d+\s*(day|week|month|quarter)s?\b/i.test(text), `${p.id} names a duration`);
  }
});

test('the copy names no model vendor, no model id and uses no em dashes', () => {
  for (const [where, text] of allText()) {
    assert.ok(!/claude|anthropic|openai|gpt|haiku|opus|sonnet/i.test(text), `${where} names a vendor or model`);
    assert.ok(!/\u2014/.test(text), `${where} has an em dash`);
  }
  // The same rule for the files that ship.
  for (const f of ['index.html', 'app.js', 'engine.js', 'forecast.js', 'content.js', 'enterprise.js', 'data.js', 'refund-case.js', 'retrieval.js', 'pilot.js']) {
    const text = fs.readFileSync(path.join(root, 'site', f), 'utf8');
    assert.ok(!/claude|anthropic/i.test(text), `site/${f} mentions a model vendor`);
  }
});

test('the page has a panel and a tab for every page it can route to', () => {
  const html = fs.readFileSync(path.join(root, 'site', 'index.html'), 'utf8');
  for (const id of PAGES) assert.ok(html.includes(`id="p-${id}"`), `no panel for ${id}`);
  const scripts = [...html.matchAll(/<script src="([^"]+)"/g)].map((m) => m[1].split('?')[0]);
  assert.deepEqual(scripts, ['data.js', 'engine.js', 'forecast.js', 'content.js', 'enterprise.js', 'refund-case.js', 'retrieval.js', 'pilot.js', 'app.js']);
  for (const s of scripts) assert.ok(exists('site/' + s), s);
  const app = fs.readFileSync(path.join(root, 'site', 'app.js'), 'utf8');
  for (const id of PAGES) assert.ok(app.includes(`'${id}'`), `app.js does not know ${id}`);
});

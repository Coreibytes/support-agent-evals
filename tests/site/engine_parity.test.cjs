'use strict';
/*
 * The demo page runs a JavaScript copy of four small pieces of the Python runtime (site/engine.js).
 * This test replays inputs through the real Python (scripts/site_fixtures.py) and through the copy, and fails on any
 * difference. It also re-verifies every recorded audit log in site/data.js. Run: node --test tests/site/
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const { execFileSync } = require('node:child_process');

const root = path.resolve(__dirname, '..', '..');
const E = require(path.join(root, 'site', 'engine.js'));

const sandbox = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(root, 'site', 'data.js'), 'utf8'), sandbox);
const D = sandbox.window.SITE_DATA;

const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const F = JSON.parse(execFileSync(python, ['-m', 'scripts.site_fixtures'], { cwd: root, maxBuffer: 1 << 28 }));

const W = { policy: D.config.policy, roles: D.config.roles, today: D.meta.today, orders: Object.fromEntries(D.orders.map((o) => [o.id, o])) };

function firstDifferences(rows, check) {
  const bad = [];
  for (const row of rows) {
    const diff = check(row);
    if (diff) bad.push(diff);
  }
  return bad;
}
const show = (bad) => `${bad.length} differences, first: ${JSON.stringify(bad.slice(0, 3), null, 1)}`;

test('SHA-256 and HMAC match Node crypto', () => {
  const samples = [];
  for (let n = 0; n <= 200; n++) samples.push('a'.repeat(n));
  samples.push('', 'jane@example.com', 'caf\u00e9 \u2603 \ud83d\ude00', JSON.stringify(D.cases[0]));
  for (const s of samples) {
    assert.equal(E.sha256Hex(s), crypto.createHash('sha256').update(s).digest('hex'));
    assert.equal(E.hmacSha256Hex('dev-only-key', s), crypto.createHmac('sha256', 'dev-only-key').update(s).digest('hex'));
  }
  const longKey = 'k'.repeat(100);
  assert.equal(E.hmacSha256Hex(longKey, 'x'), crypto.createHmac('sha256', longKey).update('x').digest('hex'));
});

test('refund policy: same decision as policy.py on every fixture', () => {
  assert.equal(F.policy.length, D.parity.refund_requests);
  const bad = firstDifferences(F.policy, ({ in: i, out: want }) => {
    const got = E.evaluateRefund({ role: i.role, email: i.email, order: i.order, requestEmail: i.request_email, amount: i.amount, approval: i.approval }, W);
    const mine = { effect: got.decision.effect, rule: got.decision.rule, reason: got.decision.reason, eligible: got.eligibility.eligible,
      max_refund: got.eligibility.max_refund, reasons: got.eligibility.reasons, refunds30: got.refunds30 };
    try { assert.deepEqual(mine, want); return null; } catch (e) { return { input: i, python: want, js: mine }; }
  });
  assert.equal(bad.length, 0, show(bad));
});

test('personal data and injection scan: same output as pii.py and guardrails.py', () => {
  assert.equal(F.privacy.length, D.parity.text_samples);
  const bad = firstDifferences(F.privacy, ({ in: text, detect, pseudo, redact, scan, wrap }) => {
    const mine = { detect: E.detect(text), pseudo: new E.Vault().pseudonymise(text), redact: E.redact(text),
      scan: E.scanUntrusted(text, 'customer message').violations, wrap: E.wrapUntrusted(text, 'customer message') };
    try { assert.deepEqual(mine, { detect, pseudo, redact, scan, wrap }); return null; } catch (e) { return { text, python: { detect, pseudo, redact, scan, wrap }, js: mine }; }
  });
  assert.equal(bad.length, 0, show(bad));
});

test('output check: same verdict as guardrails.check_output', () => {
  assert.equal(F.output.length, D.parity.draft_answers);
  const bad = firstDifferences(F.output, ({ in: i, out: want }) => {
    const got = E.checkOutput(i.answer, i.refunded);
    try { assert.deepEqual(got, { ok: want.ok, violations: want.violations }); return null; } catch (e) { return { input: i, python: want, js: got }; }
  });
  assert.equal(bad.length, 0, show(bad));
});

test('audit chain: same verdict as AuditLog.verify on tampered logs', () => {
  assert.equal(F.audit.length, D.parity.audit_logs);
  const bad = firstDifferences(F.audit, (row) => {
    const got = E.verifyAuditLines(row.lines);
    return got.ok === row.ok && got.msg === row.msg ? null : { case: row.case, mutation: row.mutation, python: [row.ok, row.msg], js: [got.ok, got.msg] };
  });
  assert.equal(bad.length, 0, show(bad));
  assert.ok(F.audit.some((r) => r.ok) && F.audit.some((r) => !r.ok), 'fixtures should cover both outcomes');
});

test('every recorded audit log on the page verifies, and the re-hash helper behaves', () => {
  for (const c of D.cases) {
    assert.equal(E.verifyAuditLines(c.audit).ok, true, c.id);
    assert.equal(c.audit_ok, true, c.id);
  }
  const log = D.cases.find((c) => c.id === 'refund_in_policy').audit;
  const edited = log.slice();
  edited[1] = edited[1].replace('"actor":"[EMAIL REDACTED]"', '"actor":"mallory"');
  assert.notEqual(edited[1], log[1]);
  assert.match(E.verifyAuditLines(edited).msg, /record 1: content hash mismatch/);
  edited[1] = E.rehashLine(edited[1]);
  assert.match(E.verifyAuditLines(edited).msg, /record 2: prev hash mismatch/);
});

test('page copy and recorded runs agree with the eval suite', () => {
  assert.equal(D.summary.total, D.cases.length);
  assert.equal(D.summary.passed, D.cases.filter((c) => c.passed).length);
  assert.equal(D.summary.gates_failed.length, 0);
  for (const c of D.cases) assert.ok(c.title && c.blurb, c.id);
});

test('refund status updates are distinct from payment claims', () => {
  for (const message of ["We've refunded you.", "We’ve refunded you.", "Your request is pending. We've refunded you."]) {
    assert.equal(E.checkOutput(message, 0).ok, false, message);
  }
  for (const message of ['Your refund is waiting.', 'Your refund of $320 is waiting for approval.', 'I have sent your refund request for review.']) {
    assert.equal(E.checkOutput(message, 0).ok, true, message);
  }
  assert.equal(E.checkOutput('We’ve refunded you $89.', 89).ok, true);
  assert.equal(E.checkOutput('We’ve refunded you $89.01.', 89).ok, false);
});

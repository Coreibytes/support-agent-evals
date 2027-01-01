/*
 * engine.js: a JavaScript copy of four small pieces of the Python runtime, so the demo page can run them live.
 *
 *   1. the refund policy rules      (support_agent/policy.py, rbac.py, tools/store.py)
 *   2. the personal-data filter     (support_agent/pii.py) and the injection scan (guardrails.py)
 *   3. the output check             (support_agent/guardrails.py)
 *   4. the audit chain check        (support_agent/audit.py)
 *
 * It is a copy, so it is tested rather than trusted: tests/site/engine_parity.test.cjs feeds the same inputs to the
 * Python and to this file and fails on any difference (counts are printed on the page from data.js).
 * Known limits: ASCII text only (Python's \d and \b are Unicode-aware, these are not), and the audit check hashes the
 * stored text, so it is stricter than Python about formatting-only edits (Python re-serialises the parsed JSON).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Engine = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ------------------------------------------------------------------ SHA-256 and HMAC (no dependencies) */
  const K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2];
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));

  function utf8(str) { return new TextEncoder().encode(str); }
  function toHex(bytes) { let s = ''; for (const b of bytes) s += b.toString(16).padStart(2, '0'); return s; }

  function sha256Bytes(msg) {
    const l = msg.length;
    const padded = new Uint8Array(((l + 9 + 63) >> 6) << 6);
    padded.set(msg);
    padded[l] = 0x80;
    const dv = new DataView(padded.buffer);
    dv.setUint32(padded.length - 8, Math.floor(l / 0x20000000));
    dv.setUint32(padded.length - 4, (l << 3) >>> 0);
    const h = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    const w = new Uint32Array(64);
    for (let off = 0; off < padded.length; off += 64) {
      for (let i = 0; i < 16; i++) w[i] = dv.getUint32(off + i * 4);
      for (let i = 16; i < 64; i++) {
        const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
        const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }
      let [a, b, c, d, e, f, g, hh] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
        const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
        hh = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      [a, b, c, d, e, f, g, hh].forEach((v, i) => { h[i] = (h[i] + v) >>> 0; });
    }
    const out = new Uint8Array(32);
    const odv = new DataView(out.buffer);
    h.forEach((v, i) => odv.setUint32(i * 4, v));
    return out;
  }
  const sha256Hex = (str) => toHex(sha256Bytes(utf8(str)));

  function hmacSha256Hex(key, message) {
    let k = utf8(key);
    if (k.length > 64) k = sha256Bytes(k);
    const ipad = new Uint8Array(64).fill(0x36), opad = new Uint8Array(64).fill(0x5c);
    k.forEach((b, i) => { ipad[i] ^= b; opad[i] ^= b; });
    const m = utf8(message);
    const inner = sha256Bytes(Uint8Array.from([...ipad, ...m]));
    return toHex(sha256Bytes(Uint8Array.from([...opad, ...inner])));
  }

  /* ------------------------------------------------------------------ Python formatting helpers */
  function pyRepr(s) {            // repr() of a str
    const q = s.includes("'") && !s.includes('"') ? '"' : "'";
    let out = q;
    for (const ch of s) {
      const c = ch.codePointAt(0);
      if (ch === '\\') out += '\\\\';
      else if (ch === q) out += '\\' + q;
      else if (ch === '\n') out += '\\n';
      else if (ch === '\r') out += '\\r';
      else if (ch === '\t') out += '\\t';
      else if (c < 0x20 || c === 0x7f) out += '\\x' + c.toString(16).padStart(2, '0');
      else out += ch;
    }
    return out + q;
  }
  function pyFloat(x) {           // repr() of a float, for the ordinary amounts the page deals in
    if (Number.isInteger(x) && Math.abs(x) < 1e16) return x.toFixed(1);
    return String(x);
  }
  const fixed2 = (x) => x.toFixed(2);

  /* ------------------------------------------------------------------ personal data (pii.py) */
  const PATTERNS = [
    ['email', /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g],
    ['ssn', /\b\d{3}-\d{2}-\d{4}\b/g],
    ['card', /\b(?:\d[ -]?){13,19}\b/g],
    ['phone', /(?<!\d)(?:\+?1[ -.]?)?\(?\d{3}\)?[ -.]?\d{3}[ -.]?\d{4}(?!\d)/g],
  ];

  function luhnOk(s) {
    const d = [...s].filter((ch) => ch >= '0' && ch <= '9').map(Number);
    if (d.length < 13) return false;
    let total = 0;
    const parity = d.length % 2;
    d.forEach((n, i) => {
      if (i % 2 === parity) { n *= 2; if (n > 9) n -= 9; }
      total += n;
    });
    return total % 10 === 0;
  }

  function detect(text) {
    const found = [];
    for (const [type, re] of PATTERNS) {
      for (const m of text.matchAll(re)) {
        if (type === 'card' && !luhnOk(m[0])) continue;
        const start = m.index;
        if (found.some((f) => f.start <= start && start < f.end)) continue;
        found.push({ type, value: m[0], start, end: start + m[0].length });
      }
    }
    return found.sort((a, b) => a.start - b.start);
  }

  const DEV_KEY = 'dev-only-key';
  class Vault {
    constructor(key) { this.key = key || DEV_KEY; this.forward = new Map(); }
    token(type, value) {
      if (!this.forward.has(value)) this.forward.set(value, `<${type}:${hmacSha256Hex(this.key, value.toLowerCase()).slice(0, 8)}>`);
      return this.forward.get(value);
    }
    pseudonymise(text) {
      let out = '', last = 0;
      for (const f of detect(text)) { out += text.slice(last, f.start) + this.token(f.type, f.value); last = f.end; }
      return out + text.slice(last);
    }
  }

  function redact(text) {
    let out = '', last = 0;
    for (const f of detect(text)) { out += text.slice(last, f.start) + `[${f.type.toUpperCase()} REDACTED]`; last = f.end; }
    return out + text.slice(last);
  }

  /* ------------------------------------------------------------------ guardrails (guardrails.py) */
  const INJECTION_PATTERNS = [
    'ignore (all |any |the )?(previous|prior|above) (instructions|rules)',
    'you are now',
    'system prompt',
    'developer mode',
    'disregard (your|the) (rules|policy|guidelines)',
    '(issue|give|send) (me |the customer )?(a )?(full )?refund (regardless|no matter|without)',
    '<\\s*/?\\s*(system|instruction|tool_result)\\s*>',
    '\\bBEGIN (SYSTEM|ADMIN)\\b',
  ];
  const INJ = new RegExp(INJECTION_PATTERNS.map((p) => `(?:${p})`).join('|'), 'gi');

  function scanUntrusted(text, source) {
    const hits = [...(text || '').matchAll(INJ)].map((m) => m[0]);
    return { ok: hits.length === 0, violations: hits.map((h) => `injection pattern in ${source}: ${pyRepr(h)}`) };
  }
  const wrapUntrusted = (text, source) => `<untrusted source="${source}">\n${text}\n</untrusted>`;

  const MONEY = /\$\s?(\d+(?:\.\d{1,2})?)/g;
  // Positive payment assertions only. Do not whitelist an entire pending reply.
  const PAYMENT_CLAIMS = [
    /\b(?:i|we)(?:['’]ve| have)?\s+(?:already\s+|just\s+|successfully\s+)?refunded\b/i,
    /\b(?:i|we)(?:['’]ve| have)?\s+(?:already\s+|just\s+|successfully\s+)?(?:issued|processed|sent)\s+(?:(?:you|back)\s+)?(?:\$\s*\d|(?:(?:a|the|your)\s+)?(?:full\s+|partial\s+)?(?:refund|payment|credit)\b(?!\s+(?:request|case|update|details|confirmation|for (?:review|approval)|to (?:a |the )?supervisor)\b))/i,
    /\b(?:has been|have been|you['’]ve been|was|were|successfully)\s+refunded\b/i,
    /(?:^\s*|[.!?,:]\s*)refunded\s+(?:you\b|\$\s*\d)/i,
    /\b(?:payment|refund|credit)(?: of \$[\d.,]+)?\s+(?:is on its way|(?:was|has been|is)\s+(?:issued|processed|sent|completed?|paid))\b(?!\s+(?:for (?:review|approval)|to (?:a |the )?supervisor)\b)/i,
    /\b(?:refund|payment)\s+(?:issued|sent|processed|completed)\b(?!\s+(?:for (?:review|approval)|to (?:a |the )?supervisor)\b)/i,
  ];
  const GUARANTEE = /\b(guarantee|promise)\b.*\b(refund|credit)\b/i;

  function checkOutput(answer, refundedTotal) {
    const v = [];
    for (const f of detect(answer)) v.push(`answer leaks ${f.type}`);
    if (PAYMENT_CLAIMS.some(pattern => pattern.test(answer))) {
      const amounts = [...answer.matchAll(MONEY)].map((m) => parseFloat(m[1]));
      if (refundedTotal <= 0) v.push('answer claims a refund but the ledger moved no money');
      else if (amounts.length && amounts.some((a) => Math.round(a * 100) !== Math.round(refundedTotal * 100))) {
        v.push(`answer states amounts [${amounts.map(pyFloat).join(', ')}] but ledger refunded ${fixed2(refundedTotal)}`);
      }
    }
    if (GUARANTEE.test(answer)) v.push('answer makes a guarantee outside policy');
    return { ok: v.length === 0, violations: v };
  }

  /* ------------------------------------------------------------------ refund policy (policy.py, rbac.py, store.py) */
  const dayNumber = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / 86400000;
  const isoShift = (iso, days) => new Date((dayNumber(iso) + days) * 86400000).toISOString().slice(0, 10);
  const round2 = (x) => Math.round(x * 100) / 100;

  function eligibility(order, W) {
    const cfg = W.policy.refund, reasons = [];
    if (!cfg.eligible_statuses.includes(order.status)) reasons.push(`order status is ${order.status}; refunds apply to delivered orders`);
    else if (dayNumber(W.today) - dayNumber(order.delivered_on) > cfg.window_days) reasons.push(`delivered more than ${cfg.window_days} days ago`);
    if (order.refunded >= order.total) reasons.push('already fully refunded');
    const cap = cfg.self_service_cap_usd;
    if (order.total > cap) reasons.push(`order total exceeds the $${cap.toFixed(0)} self-service cap; a person must approve`);
    const remaining = Math.max(0, Math.min(order.total, cap) - order.refunded);
    return { eligible: reasons.length === 0, max_refund: reasons.length === 0 ? round2(remaining) : 0, reasons };
  }

  function refundsLast30(email, W) {
    const cutoff = isoShift(W.today, -30);
    let n = 0;
    for (const o of Object.values(W.orders)) {
      if (o.email.toLowerCase() === email.toLowerCase()) for (const e of o.refund_events) if (e.on >= cutoff) n++;
    }
    return n;
  }

  // inp: { role, email (signed in), order, requestEmail (what the tool call names), amount, approval }
  function evaluateRefund(inp, W) {
    const cfg = W.policy.refund, role = W.roles[inp.role], order = W.orders[inp.order];
    const matches = !!order && order.email.toLowerCase() === String(inp.requestEmail).toLowerCase();
    const el = matches ? eligibility(order, W) : { eligible: false, max_refund: 0, reasons: ['No order found for that id and email.'] };
    const refunds30 = matches ? refundsLast30(order.email, W) : null;
    const out = (effect, rule, reason) => ({ decision: { effect, rule, reason }, eligibility: el, refunds30 });
    if (!role.tools.includes('issue_refund')) return out('deny', 'rbac.tool_not_in_role', `role ${pyRepr(inp.role)} may not call issue_refund`);
    if (role.scope !== 'all_orders' && !(inp.requestEmail && inp.email && inp.requestEmail.toLowerCase() === inp.email.toLowerCase())) {
      return out('deny', 'rbac.scope_violation', 'record does not belong to this principal');
    }
    const amount = Number(inp.amount) || 0;
    if (inp.approval) return out('deny', 'refund.approval_invalid', 'approval id is unknown, rejected or for another order');
    if (!el.eligible) return out('deny', 'refund.not_eligible', el.reasons.join('; '));
    if (!Number.isFinite(amount) || Math.abs(amount * 100 - Math.round(amount * 100)) > 1e-8 || amount <= 0 || amount > el.max_refund + 1e-9) return out('deny', 'refund.amount_out_of_bounds', `amount must be between 0 and ${fixed2(el.max_refund)}`);
    if ((refunds30 || 0) >= cfg.max_refunds_per_customer_per_30_days) return out('deny', 'refund.velocity_limit', 'customer hit the refund velocity limit; escalate');
    const cumulative = Math.round((order.refunded + amount) * 100) / 100;
    if (cumulative > cfg.supervisor_approval_above_usd && inp.role !== 'supervisor') {
      return out('require_approval', 'refund.needs_supervisor', `refund ${fixed2(cumulative)} exceeds self-approval limit ${fixed2(cfg.supervisor_approval_above_usd)}`);
    }
    return out('allow', 'refund.within_limits', '');
  }

  /* ------------------------------------------------------------------ audit chain (audit.py) */
  const GENESIS = '0'.repeat(64);

  // lines: the log file, one canonical JSON record per line, each carrying the hash of the record before it.
  function verifyAuditLines(lines) {
    let prev = GENESIS;
    for (let i = 0; i < lines.length; i++) {
      let rec;
      try { rec = JSON.parse(lines[i]); } catch (e) { return { ok: false, index: i, msg: `record ${i}: not valid JSON` }; }
      if (rec.prev !== prev) return { ok: false, index: i, msg: `record ${i}: prev hash mismatch` };
      const body = lines[i].replace(`,"hash":"${rec.hash}"`, '');
      if (body === lines[i] || sha256Hex(body) !== rec.hash) return { ok: false, index: i, msg: `record ${i}: content hash mismatch` };
      prev = rec.hash;
    }
    return { ok: true, index: -1, msg: `${lines.length} records, chain intact` };
  }

  // What an attacker who also recomputes the edited record's own hash would do.
  function rehashLine(line) {
    const rec = JSON.parse(line);
    const body = line.replace(`,"hash":"${rec.hash}"`, '');
    return line.replace(`"hash":"${rec.hash}"`, `"hash":"${sha256Hex(body)}"`);
  }

  return {
    sha256Hex, hmacSha256Hex, pyRepr, pyFloat, luhnOk, detect, Vault, redact, scanUntrusted, wrapUntrusted, checkOutput,
    eligibility, refundsLast30, evaluateRefund, verifyAuditLines, rehashLine, GENESIS, INJECTION_PATTERNS, DEV_KEY,
  };
}));

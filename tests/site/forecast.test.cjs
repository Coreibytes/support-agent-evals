'use strict';
/*
 * The cost calculator on the demo page (site/forecast.js) is plain arithmetic over the recorded conversations. These
 * tests check that arithmetic against the cost the Python ledger wrote down for the same conversations, and that odd
 * input cannot produce NaN or a negative bill. Run: node --test tests/site/forecast.test.cjs
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..', '..');
const F = require(path.join(root, 'site', 'forecast.js'));
const sandbox = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(root, 'site', 'data.js'), 'utf8'), sandbox);
const D = sandbox.window.SITE_DATA;

const list = F.shapes(D);
const prices = F.defaultPrices(D);
const cap = D.config.policy.budgets.max_cost_usd_per_conversation;
const only = (id, extra) => ({ volume: 1, mix: { [id]: 1 }, prices, size: 1, cap, ...extra });
const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) <= eps, `${a} is not within ${eps} of ${b}`);

test('each conversation costs what the Python ledger recorded for it', () => {
  for (const s of list) {
    // The ledger rounds each model call to a millionth of a dollar, so allow that much per call.
    close(F.cost(s, prices, 1), s.recordedUsd, 1e-6 * s.calls + 1e-9);
  }
});

test('the four shapes are real recorded conversations with real token counts', () => {
  assert.equal(list.length, 4);
  for (const s of list) {
    assert.ok(s.calls >= 1, s.id + ' made no model call');
    assert.ok(s.tokensIn > 0 && s.tokensOut > 0, s.id + ' has no token counts');
    assert.ok(s.tokensIn < 20000, s.id + ' looks like a planted runaway case, not typical traffic');
  }
  assert.ok(list.some((s) => s.tier === 'fast') && list.some((s) => s.tier === 'strong'));
});

test('one conversation of one shape, one month of a thousand', () => {
  for (const s of list) {
    const one = F.estimate(list, only(s.id));
    close(one.monthly, F.cost(s, prices, 1));
    close(one.perConversation, F.cost(s, prices, 1));
    const many = F.estimate(list, only(s.id, { volume: 1000 }));
    close(many.monthly, one.monthly * 1000, 1e-9 * 1000);
    close(many.calls, s.calls * 1000);
    close(many.tokensIn, s.tokensIn * 1000);
    close(many.tokensOut, s.tokensOut * 1000);
  }
});

test('the mix is scaled to add up to 100%', () => {
  const a = F.estimate(list, { volume: 5000, mix: { order_status: 3, refund_in_policy: 1 }, prices, size: 1, cap });
  const b = F.estimate(list, { volume: 5000, mix: { order_status: 75, refund_in_policy: 25 }, prices, size: 1, cap });
  close(a.monthly, b.monthly);
  close(a.rows.reduce((n, r) => n + r.share, 0), 1);
});

test('the default mix and volume give the share on the strong tier that the mix implies', () => {
  const mix = Object.fromEntries(F.SHAPES.map((s) => [s.id, s.mix]));
  const r = F.estimate(list, { volume: F.DEFAULTS.volume, mix, prices, size: 1, cap });
  const strong = list.filter((s) => s.tier === 'strong').reduce((n, s) => n + mix[s.id], 0) / Object.values(mix).reduce((a, b) => a + b, 0);
  close(r.strongShare, strong);
  assert.ok(r.monthly > 0 && r.perConversation > 0);
});

test('size scales the tokens and the bill, not the number of model calls', () => {
  const mix = Object.fromEntries(F.SHAPES.map((s) => [s.id, s.mix]));
  const base = F.estimate(list, { volume: 2000, mix, prices, size: 1, cap });
  const big = F.estimate(list, { volume: 2000, mix, prices, size: 3, cap });
  close(big.monthly, base.monthly * 3);
  close(big.tokensIn, base.tokensIn * 3);
  close(big.calls, base.calls);
});

test('a price change moves only the conversations that use that tier', () => {
  const dearer = { fast: prices.fast, strong: { in: prices.strong.in * 2, out: prices.strong.out * 2 } };
  for (const s of list) {
    const was = F.cost(s, prices, 1);
    const now = F.cost(s, dearer, 1);
    if (s.tier === 'fast') close(now, was);
    else close(now, was * 2, 1e-9);
  }
});

test('the ceiling is the cap times the volume', () => {
  const r = F.estimate(list, only('order_status', { volume: 12345 }));
  close(r.ceiling, 12345 * cap);
  assert.ok(r.monthly < r.ceiling, 'the expected bill should sit far below the ceiling');
});

test('odd input never gives NaN or a negative number', () => {
  const odd = [
    { volume: NaN, mix: { order_status: 1 }, prices, size: 1, cap },
    { volume: -5, mix: { order_status: 1 }, prices, size: 1, cap },
    { volume: 100, mix: {}, prices, size: 1, cap },
    { volume: 100, mix: { order_status: -3, refund_in_policy: 'x' }, prices, size: 1, cap },
    { volume: 100, mix: undefined, prices, size: -1, cap },
    { volume: Infinity, mix: { order_status: 1 }, prices, size: 1, cap },
    { volume: 100, mix: { order_status: 1 }, prices: { fast: { in: NaN, out: -1 }, strong: { in: 1, out: 1 } }, size: 1, cap: undefined },
  ];
  for (const input of odd) {
    const r = F.estimate(list, input);
    for (const k of ['monthly', 'perConversation', 'calls', 'tokensIn', 'tokensOut', 'strongShare', 'ceiling']) {
      assert.ok(Number.isFinite(r[k]) && r[k] >= 0, `${k} is ${r[k]} for ${JSON.stringify(input).slice(0, 80)}`);
    }
  }
});

test('the prices the calculator starts from are the ones in the config', () => {
  assert.equal(prices.fast.in, D.config.tiers.fast.input_per_m);
  assert.equal(prices.strong.out, D.config.tiers.strong.output_per_m);
});

const baseCase = {volume:10000,adoption:60,current:10,assisted:6,rate:40,fixed:1500,setup:10000};
test('only assisted tickets change handling time, subtract costs once',()=>{
  const v=F.business(baseCase,40);
  close(v.hours,400); close(v.before-v.after,400); close(v.net,14460);
  close(v.payback,10000/14460); close(v.year,14460*12-10000);
});
test('no adoption still incurs fixed and setup costs',()=>{
  const v=F.business({...baseCase,adoption:0},0);
  assert.equal(v.payback,null);close(v.net,-1500);close(v.year,-28000);
});
test('slower reviews consume additional capacity and have no payback',()=>{
  const v=F.business({...baseCase,assisted:11},45);
  close(v.hours,-100); close(v.net,-5545); assert.equal(v.payback,null);
});
test('lowering the threshold raises reviews and reduces freed time',()=>{
  const a={...baseCase,assisted:5.8,eligibleShare:.2,review:5,reuse:50};
  const v=F.business({...a,limit:250},40), lower=F.business({...a,limit:150},40);
  close(v.hours,400);close(v.reviews,240);close(v.capacity,8000);
  close(lower.reviews,480);close(lower.hours,380);close(lower.net,v.net-400);
  close(v.breakEven,(1540+10000/12)/160);
});

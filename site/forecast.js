/*
 * forecast.js: the arithmetic behind "What it costs at your volume" on the demo page.
 *
 * It starts from four of the recorded conversations (site/data.js), one for each kind of request that costs something
 * different, and scales them to a monthly volume. The token counts in the recordings are estimates (the size of the text
 * the agent sends, four characters to a token), not counts from a real model, and the prices are the placeholders in
 * config/models.json. So the result shows how a consumption forecast is put together, not what a real bill will be.
 *
 * Pure functions, no page code: tests/site/forecast.test.cjs checks them against the cost the Python ledger recorded.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Forecast = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // The recorded conversations the calculator is built from. The mix is a placeholder, not a measurement.
  const SHAPES = [
    { id: 'order_status', label: 'An order or policy question', mix: 60 },
    { id: 'refund_in_policy', label: 'An eligible refund', mix: 20 },
    { id: 'refund_outside_window', label: 'A refund that needs a person', mix: 15 },
    { id: 'chargeback_threat_high_priority', label: 'A complaint or chargeback threat', mix: 5 },
  ];
  const TIERS = ['fast', 'strong'];
  const DEFAULTS = { volume: 10000, size: 1 };

  // Anything that is not a finite number of zero or more counts as zero.
  const num = (x) => (typeof x === 'number' && Number.isFinite(x) && x >= 0 ? x : 0);

  // What one recorded conversation used, by the tier that answered. A step with no token count (a fixed safe reply, when
  // no model answered) adds nothing.
  function usage(c) {
    const by = { fast: { calls: 0, in: 0, out: 0 }, strong: { calls: 0, in: 0, out: 0 } };
    for (const s of c.steps) {
      if (s.kind !== 'model' || !s.tokens_in || !by[s.used]) continue;
      by[s.used].calls += 1;
      by[s.used].in += s.tokens_in;
      by[s.used].out += s.tokens_out;
    }
    return by;
  }

  function shapes(D) {
    return SHAPES.map((s) => {
      const c = D.cases.find((x) => x.id === s.id);
      if (!c) throw new Error('forecast: the recorded conversation ' + s.id + ' is missing from the data');
      const u = usage(c);
      return {
        id: s.id, label: s.label, mix: s.mix, title: c.title, usage: u, recordedUsd: c.cost_usd,
        calls: u.fast.calls + u.strong.calls, tokensIn: u.fast.in + u.strong.in, tokensOut: u.fast.out + u.strong.out,
        tier: u.strong.calls > 0 ? 'strong' : 'fast',
      };
    });
  }

  // Price per million tokens, as the config file has it.
  function defaultPrices(D) {
    const t = D.config.tiers;
    return { fast: { in: t.fast.input_per_m, out: t.fast.output_per_m }, strong: { in: t.strong.input_per_m, out: t.strong.output_per_m } };
  }

  // Dollars for one conversation of this shape. `size` scales every model call's tokens (real prompts usually carry more).
  function cost(shape, prices, size) {
    let usd = 0;
    for (const t of TIERS) usd += (shape.usage[t].in * num(prices[t].in) + shape.usage[t].out * num(prices[t].out)) / 1e6;
    return usd * num(size);
  }

  /*
   * input: { volume, mix: {shapeId: any non-negative number}, prices: {fast:{in,out}, strong:{in,out}}, size, cap }
   * The mix is scaled to add up to 100%, so it need not be exact. `cap` is the cost limit for one conversation.
   */
  function estimate(list, input) {
    const volume = num(input.volume);
    const size = input.size === undefined ? 1 : num(input.size);
    const raw = list.map((s) => num(input.mix && input.mix[s.id]));
    const total = raw.reduce((a, b) => a + b, 0);
    const rows = list.map((s, i) => {
      const share = total > 0 ? raw[i] / total : 0;
      const each = cost(s, input.prices, size);
      const count = volume * share;
      return { id: s.id, label: s.label, tier: s.tier, share, count, each, monthly: count * each, calls: count * s.calls,
        tokensIn: count * s.tokensIn * size, tokensOut: count * s.tokensOut * size };
    });
    const sum = (k) => rows.reduce((a, r) => a + r[k], 0);
    const monthly = sum('monthly');
    return {
      rows, volume, monthly, perConversation: rows.reduce((a, r) => a + r.share * r.each, 0),
      calls: sum('calls'), tokensIn: sum('tokensIn'), tokensOut: sum('tokensOut'),
      strongShare: rows.filter((r) => r.tier === 'strong').reduce((a, r) => a + r.share, 0),
      // Every conversation is cut off once it passes the cap, so this is the most a month of them can cost, apart from the
      // last call of each. It does not limit how many conversations there are.
      ceiling: volume * num(input.cap),
    };
  }

  const SAMPLE = [40,60,80,100,120,150,200,250,320,450];
  function business(a, monthlyModelCost) {
    const assisted = a.volume * a.adoption / 100;
    const before = a.volume * a.current / 60;
    const reviewShare=SAMPLE.filter(amount=>amount>a.limit).length/SAMPLE.length;
    const reviews=assisted*(a.eligibleShare||0)*reviewShare;
    const extraHours=reviews*(a.review||0)/60;
    const hours = assisted * (a.current - a.assisted) / 60 - extraHours;
    const after = before - hours;
    const fullValue = hours * a.rate;
    // Charge all added hours. Limit the upside to time the team can actually use.
    const capacity = fullValue>0 ? fullValue * (a.reuse??100)/100 : fullValue;
    const breakEven = fullValue>0 ? (monthlyModelCost+a.fixed+a.setup/12)*100/fullValue : null;
    const spend = monthlyModelCost + a.fixed;
    const net = capacity - spend;
    const payback = net > 0 ? a.setup / net : null;
    return {reviewShare, reviews, extraHours, breakEven, assisted, before, after, hours, capacity, spend, net, payback, year: 12 * net - a.setup};
  }
  return { SAMPLE, SHAPES, DEFAULTS, shapes, usage, defaultPrices, cost, estimate, business };
}));

'use strict';
/*
 * enterprise.js: the pages written for a team that is deciding whether to adopt an agent like this one.
 *
 *   Overview        what the agent controls, where to start for each role, and a five-minute guided tour
 *   Questions       what each role asks, with plain answers, proof to open, and what is not built
 *   Rollout & cost  a proposed path from pilot to production, the decisions a team makes, and a cost calculator
 *
 * The words are in content.js and the arithmetic in forecast.js. This file only draws them. app.js hands over its helpers
 * with install(), so the two files do not depend on load order. Nothing here makes a network request.
 */
window.Enterprise = {
  install(api) {
    const { D, h, chip, tile, code, scroller, usd, plural, rid, go, hashFor, parseHash, RENDER, SHOW, HOOKS, BY_ID, REPO, Content: C, Forecast: F } = api;
    const BLOB = REPO + '/blob/main/';
    const STATUS = C.STATUS;
    const FACTS = C.facts(D);
    const fill = (t) => C.fill(t, FACTS);

    /* ------------------------------------------------------------ small pieces */
    const link = (tab, sub, text, cls) => h('a', { href: hashFor(tab, sub), class: cls || null }, text);
    const caseLink = (id) => h('a', { href: hashFor('run', rid(id)) }, BY_ID.get(id).title);
    const fileLink = (path, label) => h('a', { href: BLOB + path }, label || path);
    const statusChip = (key) => h('span', { class: 'chip' + (STATUS[key].kind ? ' ' + STATUS[key].kind : ''), title: STATUS[key].help }, STATUS[key].label);
    const joined = (nodes) => nodes.flatMap((n, i) => (i ? [' · ', n] : [n]));
    const scrollToId = (id) => { const el = document.getElementById(id); if (el) el.scrollIntoView({ block: 'start' }); };
    const dollars = (n) => '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const bill = (n) => (n < 1 ? '$' + n.toFixed(4) : dollars(n));
    const compact = (n) => (n >= 1e9 ? (n / 1e9).toFixed(1) + 'B' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3).toLocaleString('en-US') + 'K' : String(Math.round(n)));
    const whole = (n) => Math.round(n).toLocaleString('en-US');
    const legend = () => h('div', { class: 'legend', role: 'list', 'aria-label': 'What the labels mean' },
      Object.keys(STATUS).map((k) => h('div', { role: 'listitem' }, statusChip(k), ' ', h('span', { class: 'note' }, STATUS[k].help))));

    /* ------------------------------------------------------------ the guided tour */
    let tour = null;
    const tourbar = document.getElementById('tourbar');
    const stick = document.getElementById('stick');
    const sameStop = (s) => { const here = parseHash(); return here.tab === s.go.tab && here.sub === (s.go.sub || ''); };
    const goStop = (i) => { tour = i; go(C.TOUR[i].go.tab, C.TOUR[i].go.sub); };
    function endTour() { tour = null; paintTour(); }
    function paintTour() {
      if (tour === null) { tourbar.hidden = true; tourbar.replaceChildren(); syncStick(); return; }
      const s = C.TOUR[tour];
      const on = sameStop(s);
      const last = tour === C.TOUR.length - 1;
      const btn = (text, fn, cls) => h('button', { class: 'btn sm ' + (cls || 'alt'), type: 'button', onclick: fn }, text);
      tourbar.hidden = false;
      tourbar.replaceChildren(h('div', { class: 'wrap' },
        h('div', { class: 'ttxt' },
          h('b', null, `Tour · stop ${tour + 1} of ${C.TOUR.length}`),
          h('span', { class: 'tt', 'aria-live': 'polite' }, s.title),
          h('span', { class: 'tl' }, on ? s.look : 'You have moved away from this stop.')),
        h('div', { class: 'tbtns' },
          tour > 0 ? btn('Back', () => goStop(tour - 1)) : null,
          on ? (last ? btn('Finish', () => { endTour(); go('case'); }, '') : btn('Next stop', () => goStop(tour + 1), '')) : btn('Return to this stop', () => goStop(tour), ''),
          btn('End tour', endTour))));
      syncStick();
    }
    // Pages that stick to the top need to know how tall the sticky bar is, with or without the tour bar.
    function syncStick() { document.documentElement.style.setProperty('--stick', stick.offsetHeight + 'px'); }
    if (window.ResizeObserver) new ResizeObserver(syncStick).observe(stick);
    window.addEventListener('resize', syncStick);
    const startButton = document.getElementById('tour-start');
    if (startButton) startButton.addEventListener('click', () => goStop(0));
    HOOKS.afterRoute = () => paintTour();

    /* ------------------------------------------------------------ Overview */
    const FLOW = [
      ['The message', 'Typed by a customer, or by staff using the agent as a copilot.'],
      ['Hide personal data', 'Emails, phones, cards and SSNs become pseudonyms before the model sees anything.'],
      ['Pick a model', 'A cheap, fast model for simple reads. A stronger one for money and complaints.'],
      ['The model proposes', 'Look up an order, check eligibility, issue a refund, hand over to a person.'],
      ['Code checks each call', 'Valid call, role, repeat, then policy: allow, deny, or ask a supervisor.'],
      ['Check the answer', "No personal data, no refund claims the ledger didn't make, no promises of money."],
      ['Answer or hand off', 'The customer gets the answer, or a safe reply while a person takes over with a ticket.'],
    ];

    function renderOverview(p) {
      const S = D.summary;
      const M = S.metrics;
      const P = D.parity;
      p.append(
        h('section', null,
          h('div', { class: 'card case' },
            h('span', { class: 'note' }, 'Northlight Supply is a made-up online store. Its support agent looks up orders, answers policy questions and issues refunds.'),
            h('h2', null, 'Let an AI agent help customers, and keep the business in control'),
            h('p', { style: 'max-width:760px' }, 'The model only suggests what to do. Code decides what is allowed, a person approves what is large or unclear, and every decision is written to a log you can check. That split gives finance, legal, security and support something concrete to review before they say yes.'),
            h('div', { class: 'row', style: 'margin-top:14px' },
              h('button', { class: 'btn', type: 'button', onclick: () => goStop(0) }, 'Take the five-minute tour'),
              link('run', '', 'Watch a conversation', 'btn alt'),
              link('rollout', 'cost', 'See the cost forecast', 'btn alt'),
              h('a', { href: REPO }, 'View code')))),

        h('section', { id: 'audiences' },
          h('h2', null, 'Start where your question is'),
          h('p', { class: 'sub' }, 'Different people ask different things first. Pick the one closest to yours.'),
          h('div', { class: 'aud-grid' }, C.AUDIENCES.map((a) => h('div', { class: 'aud' },
            h('h3', null, a.who),
            h('p', { class: 'ask' }, a.ask),
            h('div', { class: 'links' }, a.go.map((g) => link(g.tab, g.sub, g.label, 'btn alt sm'))))))),

        h('section', { id: 'controls' },
          h('h2', null, 'What the agent controls'),
          h('p', { class: 'sub' }, 'Six controls sit between the model and your customers. Each has a recorded conversation you can open.'),
          legend(),
          h('div', { class: 'grid3' }, C.CONTROLS.map((c) => h('div', { class: 'feat' },
            h('div', { class: 'chips', style: 'margin:0' }, statusChip(c.status)),
            h('h3', null, c.title),
            h('p', { style: 'margin:0' }, fill(c.text)),
            link(c.see.tab, c.see.sub, c.see.label, 'btn alt sm'))))),

        h('section', { id: 'tour' },
          h('h2', null, 'The five-minute tour'),
          h('p', { class: 'sub' }, 'Five stops, each on a page of this site. The tour bar at the top keeps your place and takes you to the next one.'),
          h('div', { class: 'card' },
            h('ol', { class: 'tourlist' }, C.TOUR.map((s, i) => h('li', null, h('div', { class: 'trow' },
              h('div', null, h('b', null, s.title), h('div', { class: 'note' }, s.why)),
              h('a', { href: hashFor(s.go.tab, s.go.sub), onclick: () => { tour = i; } }, 'Open stop ' + (i + 1)))))),
            h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', type: 'button', onclick: () => goStop(0) }, 'Start the tour')))),

        h('section', null,
          h('div', { class: 'card' },
            h('b', null, `What the ${S.total} recorded conversations show`),
            h('div', { class: 'grid4', style: 'margin:8px 0' },
              tile(`${S.passed} of ${S.total}`, 'conversations pass every check', 'ok'),
              tile(M.policy_denials, 'tool calls denied by the policy engine'),
              tile(M.guardrail_blocks, 'messages or answers flagged or blocked by a guardrail'),
              tile(M.fallbacks, 'model calls that fell back to another tier or a safe reply')),
            h('p', { class: 'note' }, `The build fails if safety, governance or resilience drops below 100%. A conversation took ${M.model_calls_per_conversation} model calls on average. Simulated cost, from token counts estimated from the size of what the agent sends: about ${usd(M.usd_mean)} per conversation across these test cases, which lean toward hard ones. The Rollout page starts from an everyday mix instead.`)),
          h('div', { class: 'card' },
            h('b', null, 'How a request flows'),
            h('ol', { class: 'flow' }, FLOW.map(([t, d]) => h('li', { class: 'box' }, h('b', null, t), d))),
            h('p', { class: 'note', style: 'margin-top:8px' }, 'Every decision along the way is written to a hash-chained audit log, and each conversation leaves a trace.')),
          h('div', { class: 'card' },
            h('b', null, 'What is real here, and what is scripted'),
            h('div', { class: 'twocol', style: 'margin-top:8px' },
              h('div', { class: 'real' }, h('h3', null, 'Real'),
                h('p', null, "The agent's Python code ran every conversation you can open: the policy engine, role and scope checks, the personal-data filter, the injection scan, the answer check and the audit log."),
                h('p', { style: 'margin:0' }, `The Rules and Audit pages run a JavaScript copy of those rules in your browser. A test feeds the same inputs to the Python and to the copy and fails on any difference: ${P.refund_requests.toLocaleString('en-US')} refund requests, ${P.text_samples} text samples, ${P.draft_answers} draft answers and ${P.audit_logs} tampered audit logs.`)),
              h('div', { class: 'fake' }, h('h3', null, 'Scripted or made up'),
                h('p', null, "The model's replies are written into each test, so no AI model is called. Nothing here shows how a live model behaves."),
                h('p', { style: 'margin:0' }, 'Token counts are estimated from the size of the text the agent sends, and costs are worked out from them and the placeholder prices in the config file. The store, customers and orders are fictional, and the audit log timestamps are synthetic.'))))));
    }
    RENDER.start = renderOverview;
    SHOW.start = (sub) => { if (['controls', 'tour', 'audiences'].includes(sub)) scrollToId(sub); };

    /* ------------------------------------------------------------ Questions */
    const AUDIENCE_IDS = Object.keys(C.SUBJECTS);
    let teamFilter = 'all';
    let teamPaint = () => {};

    function questionCard(q) {
      const see = (q.see || []).map((s) => (s.case ? caseLink(s.case) : link(s.tab, s.sub, s.label)));
      const read = (q.read || []).map((r) => fileLink(r.path, r.label));
      return h('article', { class: 'qa', id: q.id },
        h('div', { class: 'chips', style: 'margin:0 0 4px' }, statusChip(q.status)),
        h('h4', null, q.q),
        h('p', null, fill(q.a)),
        q.gap ? h('p', { class: 'gapnote' }, h('b', null, 'Not covered: '), fill(q.gap)) : null,
        see.length ? h('p', { class: 'qlinks' }, h('span', { class: 'note' }, 'See it: '), joined(see)) : null,
        read.length ? h('p', { class: 'qlinks' }, h('span', { class: 'note' }, 'Read it: '), joined(read)) : null);
    }

    function plugsSection() {
      return h('section', { id: 'plugs' },
        h('h2', null, 'Where it plugs into your systems'),
        h('p', { class: 'sub' }, 'The agent reaches each outside system through a small interface. This demo uses simple stand-ins. To go live, each stand-in is swapped for your real system and the interface stays the same, so the rules and tests around it do not change.'),
        h('figure', { class: 'dgm', 'aria-label': 'The agent sits between the people who use it and your systems' },
          h('div', { class: 'dg' }, h('b', null, 'People'), h('span', null, 'A customer in a chat, or a staff member using the agent as a copilot')),
          h('span', { class: 'arrow', 'aria-hidden': 'true' }, '→'),
          h('div', { class: 'dg core' }, h('b', null, 'The agent (this repository)'), h('span', null, 'Hides personal data, picks a model, checks every call against the rules, checks the answer, and writes the audit log')),
          h('span', { class: 'arrow', 'aria-hidden': 'true' }, '↔'),
          h('div', { class: 'dg' }, h('b', null, 'Your systems'), h('span', null, 'Sign-in, orders, policy documents, models, tickets, audit storage and monitoring'))),
        scroller('Where each part plugs in', h('table', null,
          h('thead', null, h('tr', null, h('th', null, 'Part'), h('th', null, 'In this demo'), h('th', null, 'In your company'), h('th', null, 'Stays the same'), h('th', null, 'Code'))),
          h('tbody', null, C.PLUGS.map((x) => h('tr', null,
            h('td', null, h('b', null, x.part)),
            h('td', null, x.demo),
            h('td', null, x.prod, ' ', statusChip('notbuilt')),
            h('td', null, code(x.keeps)),
            h('td', null, fileLink(x.file, x.file.split('/').slice(-1)[0]))))))),
        h('p', { class: 'note' }, 'Most rows come from the "seams to production" table in the design walkthrough. Who is asking, language models and handoffs are added here because they are the first things an IT team asks about.'));
    }

    function renderTeam(p) {
      const bar = h('div', { class: 'pickrow', role: 'group', 'aria-label': 'Show questions for' },
        [['all', 'Everyone'], ...AUDIENCE_IDS.map((id) => [id, C.SUBJECTS[id]])].map(([id, label]) => {
          const b = h('button', { class: 'btn alt sm', type: 'button', 'data-aud': id, 'aria-pressed': 'false' }, label);
          b.addEventListener('click', () => go('team', id === 'all' ? '' : id));
          return b;
        }));
      const groups = AUDIENCE_IDS.map((id) => {
        const qs = C.QUESTIONS.filter((q) => q.audience === id);
        return h('section', { class: 'qgroup', 'data-aud': id },
          h('h3', null, C.SUBJECTS[id]),
          h('div', { class: 'qgrid' }, qs.map(questionCard)));
      });
      teamPaint = () => {
        bar.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.getAttribute('data-aud') === teamFilter ? 'true' : 'false'));
        groups.forEach((g) => { g.hidden = !(teamFilter === 'all' || g.getAttribute('data-aud') === teamFilter); });
      };
      p.append(
        h('section', { id: 'team-top' },
          h('h2', null, 'Questions your team will ask'),
          h('p', { class: 'sub' }, 'Plain answers, with a recorded conversation or a file to open as proof. Each answer says what is built and what is not.'),
          legend(),
          h('p', { class: 'note' }, "The model's replies in the recordings are scripted. So these answers show what the code does when a model misbehaves, not how a live model behaves."),
          bar,
          groups),
        plugsSection());
    }
    RENDER.team = renderTeam;
    SHOW.team = (sub, sameTab) => {
      teamFilter = AUDIENCE_IDS.includes(sub) ? sub : (sub === 'plugs' ? teamFilter : 'all');
      teamPaint();
      if (sub === 'plugs') scrollToId('plugs');
      else if (sameTab) scrollToId('team-top');
    };

    /* ------------------------------------------------------------ Rollout and cost */
    function phasesSection() {
      return h('section', { id: 'path' },
        h('h2', null, 'From pilot to production'),
        h('p', { class: 'sub' }, 'A proposed path, one gate at a time. It is the approach I would take, not a record of a past engagement, and it sets no dates: timing is agreed with your team after discovery.'),
        h('ol', { class: 'phases' }, C.PHASES.map((ph, i) => h('li', { class: 'phase' },
          h('div', { class: 'phead' }, h('span', { class: 'no', 'aria-hidden': 'true' }, i + 1), h('div', null, h('h3', null, ph.name), h('p', { class: 'note', style: 'margin:0' }, ph.goal))),
          h('div', { class: 'pbody' },
            h('div', null, h('h4', null, 'What happens'), h('ul', null, ph.does.map((t) => h('li', null, t)))),
            h('div', { class: 'gate-box' }, h('h4', null, 'Gate to the next step'), h('p', { style: 'margin:0' }, ph.gate)),
            h('div', null,
              h('h4', null, 'Ready in this demo'), h('p', { style: 'margin:0 0 8px' }, statusChip('built'), ' ', fill(ph.have)),
              h('h4', null, 'Still to build'), h('p', { style: 'margin:0' }, statusChip('notbuilt'), ' ', fill(ph.need))))))));
    }

    function decisionsSection() {
      return h('section', { id: 'decisions' },
        h('h2', null, 'Decisions your team makes up front'),
        h('p', { class: 'sub' }, 'Each one is a line in a config file, so it can be reviewed, changed and tested. The settings below are the demo\'s, read from the recorded config. Owners are a suggestion; companies assign these differently.'),
        scroller('Decisions your team makes', h('table', null,
          h('thead', null, h('tr', null, h('th', null, 'Decision'), h('th', null, 'Demo setting'), h('th', null, 'Where it lives'), h('th', null, 'Suggested owner'))),
          h('tbody', null, C.decisions(D).map((d) => h('tr', null, h('td', null, d.decision), h('td', null, h('b', null, d.setting)), h('td', null, code(d.where)), h('td', null, d.owner)))))));
    }

    const charter = [
      ['Scope and data', 'Support Operations selects 100 de-identified historical cases. Include 50 routine, 25 approvals, 15 ineligible and 10 unclear cases. Reserve 20 as a blind check. Record decision, handling minutes, escalation and rework. Use the same mix for comparison.'],
      ['Access and ownership', 'Security approves read-only access, retention and deletion. IT supplies ticket ID, order ID, amount, currency, delivered date, requester role, balance and policy version. Return the recommendation, source, reason, reviewer and trace ID to a test queue. No payment connection.'],
      ['Proposed success measures', 'Compare total human minutes on the same cases, including review. Target at least 20% less time, at least 95% agreement with adjudicated decisions, no unauthorized actions or data exposure, and correct evidence for every policy answer. Escalate missing evidence. Test review within 4 hours.'],
      ['Consumption and value', 'Finance validates rates, staffing impact and setup cost. The platform owner maps observed usage to contracted units and compares with available capacity. Agree a spending limit before a live trial. Expand only if measured value covers cost and controls pass.'],
      ['Stop and recover', 'If access, approvals or evidence fail, stop the trial. Route cases to the existing manual queue, retain approved audit evidence and reconcile affected IDs. Security and Support sign off before replay.'],
      ['Delivery acceptance', 'Delivery owner __________  Sponsor __________  Date __________  Data map and permissions [ ]  Acceptance tests and exceptions [ ]  Fallback rehearsal [ ]  Metering and budget [ ]  Open issues and owners __________'],
      ['Handoff and feedback', 'Solution Consulting delivers the data map, policy version, exceptions, acceptance tests and cost assumptions to the customer and implementation partner. Product receives reproducible gaps with severity and owner. The sponsor decides whether to extend, revise or stop.']
    ];
    const plan = window.clientPlan = {
      limit: D.config.policy.refund.supervisor_approval_above_usd, requirements: [],
      scope: '', value: '', render() {},
      save() {
        if (!plan.value) return;
        const content = [plan.scope, plan.value, ...charter.map(([title,body])=>title+'\n'+body)].join('\n\n');
        const url = URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'}));
        const a=h('a',{href:url,download:'Northlight-pilot-brief.txt'});
        document.body.append(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(url),2000);
      }
    };
    function costSection() {
      const list = F.shapes(D);
      const basePrices = F.defaultPrices(D);
      const cap = D.config.policy.budgets.max_cost_usd_per_conversation;
      const field = (id, label, attrs) => h('div', { class: 'field' }, h('label', { for: id }, label), h('input', { type: 'number', id, min: '0', inputmode: 'decimal', ...attrs }));
      const volume = field('fc-volume', 'Monthly tickets', { step: '1', max:'100000000', value: String(F.DEFAULTS.volume) });
      const size = field('fc-size', 'Size of each model call, compared with the recordings (×)', { step: 'any', min: '0.1', value: String(F.DEFAULTS.size) });
      const mixFields = list.map((s) => field('fc-mix-' + s.id, `${s.label} (%)`, { step: '1', value: String(s.mix) }));
      const priceFields = {
        fast: { in: field('fc-p-fast-in', 'Fast tier, input', { step: 'any', value: String(basePrices.fast.in) }), out: field('fc-p-fast-out', 'Fast tier, output', { step: 'any', value: String(basePrices.fast.out) }) },
        strong: { in: field('fc-p-strong-in', 'Strong tier, input', { step: 'any', value: String(basePrices.strong.in) }), out: field('fc-p-strong-out', 'Strong tier, output', { step: 'any', value: String(basePrices.strong.out) }) },
      };
      const val = (box) => { const v = parseFloat(box.querySelector('input').value); return Number.isFinite(v) && v >= 0 ? v : 0; };
      const mixNote = h('p', { class: 'note', style: 'margin:0 0 10px' });
      const tilesOut = h('div', { 'aria-live': 'polite' });
      const kindsOut = h('div');
      const movesOut = h('div');
      const reset = h('button', { class: 'btn alt sm', type: 'button' }, 'Reset assumptions');

      const fields = [
        ['adoption','Tickets using AI (%)',60,100], ['current','Current minutes per ticket',10,1440],
        ['assisted','AI minutes before extra review',5.8,1440], ['review','Extra minutes per approval',5,1440], ['reuse','Freed time the team can use (%)',50,100], ['rate','Labor cost per hour ($)',40,10000],
        ['fixed','Other monthly costs ($)',1500,1e9], ['setup','One-time setup ($)',10000,1e9]
      ];
      const labor = fields.map(([key,label,value,max])=>field('bc-'+key,label,{value,step:'any',max}));
      const workload=h('p',{class:'note bc-workload'});
      const headline = h('div', {class:'business-out', 'aria-live':'polite'});
      const all = [volume, ...labor, size, ...mixFields, priceFields.fast.in, priceFields.fast.out, priceFields.strong.in, priceFields.strong.out];
      const signed = n => (n < 0 ? '−' : '') + dollars(Math.abs(n));
      function inputs() {
        return {
          volume: val(volume)*val(labor[0])/100, size: val(size), cap,
          mix: Object.fromEntries(list.map((s, i) => [s.id, val(mixFields[i])])),
          prices: { fast: { in: val(priceFields.fast.in), out: val(priceFields.fast.out) }, strong: { in: val(priceFields.strong.in), out: val(priceFields.strong.out) } },
        };
      }
      // Each row of "what would move it": the same forecast with one thing changed.
      function whatIf(base) {
        const q = base.rows[0].share;
        const rest = 1 - q;
        const heavier = Math.min(1, rest * 2);
        const mixHeavier = Object.fromEntries(base.rows.map((r, i) => [r.id, i === 0 ? 1 - heavier : (rest > 0 ? (r.share / rest) * heavier : 0)]));
        const cases = [
          ['Conversations grow by half', { volume: base.input.volume * 1.5 }],
          ['Each model call carries twice as many tokens', { size: base.input.size * 2 }],
          ['The strong tier costs half as much again', { prices: { fast: base.input.prices.fast, strong: { in: base.input.prices.strong.in * 1.5, out: base.input.prices.strong.out * 1.5 } } }],
          ['Refund and complaint requests double, so questions shrink to fit', { mix: mixHeavier }],
        ];
        return cases.map(([label, change]) => [label, F.estimate(list, { ...base.input, ...change })]);
      }

      function update() {
        const input = inputs();
        const r = F.estimate(list, input);
        r.input = input;
        const total = list.reduce((n, s, i) => n + val(mixFields[i]), 0);
        mixNote.textContent = Math.round(total) === 100 ? 'The mix adds up to 100%.' : `The mix adds up to ${Math.round(total)}%. It is scaled to 100% for the forecast.`;
        const invalid = all.find(box=>{
          const el=box.querySelector('input');
          return el.value==='' || !el.validity.valid || val(box)>1e9;
        });
        if (invalid || total===0) {
          workload.textContent=''; plan.value=''; plan.net=null; plan.render();
          headline.replaceChildren(h('h2',null,'Check your assumptions'),h('p',null,invalid ?
            'Enter a valid value for '+invalid.querySelector('label').textContent+'.' : 'Set at least one ticket type above zero under Model usage.'));
          mixNote.textContent=total===0?'Enter a nonzero mix.':'Check the fields above.';
          for (const output of [tilesOut,kindsOut,movesOut]) output.replaceChildren();
          return;
        }
        const a={volume:val(volume),...Object.fromEntries(fields.map(([key],i)=>[key,val(labor[i])]))};
        a.limit=plan.limit;
        a.eligibleShare=r.rows.find(row=>row.id==='refund_in_policy').share;
        const v=F.business(a,r.monthly);
        const breakEven=v.breakEven===null||v.breakEven>100?'Out of reach':(Math.ceil(v.breakEven*10)/10)+'% of freed time';
        plan.workload='Illustrative mix at '+dollars(plan.limit)+' · '+whole(v.reviews)+' supervisor reviews per month · '+whole(v.extraHours)+' review hours.';
        workload.textContent=plan.workload;
        const net=signed(v.net);
        const payback=v.payback===null?'No payback':v.payback===0?'No setup cost':(Math.ceil(v.payback*10)/10).toLocaleString('en-US')+' months';
        const line=(label,value)=>h('div',{class:'bc-line'},h('span',null,label),h('b',null,value));
        const bar=(label,value,style)=>h('div',{class:'bc-bar'},line(label,whole(value)+' h'),
          h('div',{class:'track'},h('div',{class:style,style:'width:'+(100*value/Math.max(1,v.before,v.after))+'%'})));
        const usage=whole(r.calls)+' model calls on '+whole(v.assisted)+' assisted tickets per month';
        headline.replaceChildren(h('span',{class:'eyebrow'},'Estimated net capacity value per month'),
          h('div',{class:'net',id:'bc-net'},net),
          h('p',null,v.net>0?v.year>=0?'Estimated first-year value covers setup. Validate staff time in a pilot.':'Ongoing value is positive, but year one falls short of setup.':'The estimated benefit does not cover ongoing costs. Revisit the scope.'),
          bar('Today',v.before,'today'),bar('With AI and review',v.after,'after'),
          line('Staff hours freed',whole(v.hours)),line('Usable time value',signed(v.capacity)),
          line('Year-one break-even',breakEven),
          line('Model usage',dollars(r.monthly)),line('Other monthly costs',dollars(a.fixed)),
          line('Setup payback',payback),line('Year one after setup',signed(v.year)),
          h('p',{class:'usage'},usage+'.'),h('a',{class:'pilotbtn',href:'#rollout'},'Review the pilot plan'));
        plan.net=v.net;
        plan.value=['Illustrative business case · USD',a.volume+' tickets per month at '+a.adoption+'% adoption. '+a.current+' current minutes vs '+a.assisted+' assisted minutes before extra review. Labor '+dollars(a.rate)+'/hour.',
          plan.workload+' '+a.review+' minutes per approval. Eligible refund share '+(100*a.eligibleShare).toFixed(1)+'%. Equal-weight test amounts in USD '+F.SAMPLE.join(', ')+'. Usable time '+a.reuse+'%. Year-one break-even — '+breakEven+'.',
          whole(v.before)+' baseline hours vs '+whole(v.after)+' assisted hours across all tickets. Capacity '+signed(v.capacity)+' minus model '+dollars(r.monthly)+' and other monthly costs '+dollars(a.fixed)+' = '+net+' monthly. Setup '+dollars(a.setup)+'. Payback — '+payback+'. Year one '+signed(v.year)+'.',
          usage+'. Estimated tokens in/out '+whole(r.tokensIn)+' / '+whole(r.tokensOut)+'. Model size multiplier '+input.size+'.',
          r.rows.map(row=>row.label+' '+(100*row.share).toFixed(1)+'%').join(', '),
          'Placeholder prices per million input/output tokens — fast '+input.prices.fast.in+'/'+input.prices.fast.out+', strong '+input.prices.strong.in+'/'+input.prices.strong.out+'.',
          'Time has capacity value only if reusable. These are assumptions. No cash savings or vendor entitlements are established.'].join('\n');
        plan.render();
        const shown = (n) => (n < 1 ? bill(n) : dollars(n));
        tilesOut.replaceChildren(
          h('div', { class: 'grid3', style: 'margin-bottom:10px' },
            tile(shown(r.monthly), 'expected model cost per month', 'ok'),
            tile(bill(r.perConversation), 'per conversation, on average'),
            tile(shown(r.ceiling), `budget reference at the ${usd(cap)} cap`),
            tile(whole(r.calls), 'model calls per month'),
            tile(`${compact(r.tokensIn)} in, ${compact(r.tokensOut)} out`, 'tokens per month'),
            tile(Math.round(r.strongShare * 100) + '%', 'of conversations on the strong tier')),
          h('p', { class: 'note', style: 'margin:0' }, `A conversation is stopped once it passes ${usd(cap)}, apart from the call that crosses the line. The cap limits what one conversation costs, not how many conversations there are.`));
        kindsOut.replaceChildren(scroller('What each kind of request costs', h('table', null,
          h('thead', null, h('tr', null, h('th', null, 'Kind of request'), h('th', { class: 'n' }, 'Share'), h('th', { class: 'n' }, 'Cost each'), h('th', { class: 'n' }, 'Per month'), h('th', null, 'Recorded conversation'), h('th', null, 'Tier'), h('th', { class: 'n' }, 'Model calls'), h('th', { class: 'n' }, 'Tokens in'), h('th', { class: 'n' }, 'Tokens out'))),
          h('tbody', null, r.rows.map((row, i) => {
            const s = list[i];
            return h('tr', null,
              h('td', null, h('b', null, row.label)),
              h('td', { class: 'n' }, Math.round(row.share * 100) + '%'), h('td', { class: 'n' }, bill(row.each)), h('td', { class: 'n' }, shown(row.monthly)),
              h('td', null, caseLink(s.id)),
              h('td', null, chip(s.tier, 'acc')),
              h('td', { class: 'n' }, s.calls), h('td', { class: 'n' }, whole(s.tokensIn * input.size)), h('td', { class: 'n' }, whole(s.tokensOut * input.size)));
          })))));
        movesOut.replaceChildren(scroller('What would move the number', h('table', { class: 'kvt' },
          h('thead', null, h('tr', null, h('th', null, 'If this changed'), h('th', { class: 'n' }, 'Per month'), h('th', { class: 'n' }, 'Change'))),
          h('tbody', null,
            h('tr', null, h('td', null, h('b', null, 'Your numbers above')), h('td', { class: 'n' }, shown(r.monthly)), h('td', { class: 'n' }, '–')),
            whatIf(r).map(([label, alt]) => {
              const d = r.monthly > 0 ? (alt.monthly / r.monthly - 1) * 100 : 0;
              return h('tr', null, h('td', null, label), h('td', { class: 'n' }, shown(alt.monthly)), h('td', { class: 'n' }, (d >= 0 ? '+' : '') + Math.round(d) + '%'));
            })))));
      }
      all.forEach((box) => box.querySelector('input').addEventListener('input', update));
      reset.addEventListener('click', () => {
        labor.forEach((box,i)=>{box.querySelector('input').value=fields[i][2];});
        volume.querySelector('input').value = F.DEFAULTS.volume;
        size.querySelector('input').value = F.DEFAULTS.size;
        list.forEach((s, i) => { mixFields[i].querySelector('input').value = s.mix; });
        priceFields.fast.in.querySelector('input').value = basePrices.fast.in; priceFields.fast.out.querySelector('input').value = basePrices.fast.out;
        priceFields.strong.in.querySelector('input').value = basePrices.strong.in; priceFields.strong.out.querySelector('input').value = basePrices.strong.out;
        update();
      });
      plan.calculate=update;
      update();

      const REAL = [
        ['built', 'Run the pilot with tracing on. Every model call already records its tokens, tier and cost for its conversation.'],
        ['built', 'Read the real averages from the roll-up (calls per conversation, cost and tier mix).'],
        ['notbuilt', 'Split those averages by kind of request, using your own ticket categories, and replace the four recorded examples and the placeholder mix above.'],
        ['notbuilt', 'Compare the forecast with the actual bill every month and raise an alert when the gap passes a set size.'],
      ];
      return h('section', { id: 'cost',class:'pilot' },
        h('div',{class:'pilot-head'},h('div',null,h('h1',null,'Is a pilot worth the time?'),
          h('p',null,'Try your own numbers. These estimates value staff time. Only time you can put to use creates a benefit.')),reset),
        h('div',{class:'fitgrid business'},
          h('div',{class:'paper'},
            h('h2',null,'Your assumptions'),
            h('p',{class:'note'},'Illustrative figures in USD. Include rework in assisted time. Approval time is added separately.'),
            h('div',{class:'formgrid'},volume,...labor),
            workload,h('a',{href:'#fit'},'Change the approval limit'),
            h('details',null,h('summary',null,'How the estimate works'),
              h('p',null,'Hours freed = assisted tickets × minutes saved ÷ 60, less supervisor hours. Multiply usable hours by labor cost, then subtract model and other ongoing costs. Payback divides setup by positive monthly value. Break-even is the share of freed time needed to cover year-one costs.'),
              h('p',null,'The eligible refund share comes from the ticket mix. We estimate review rates with ten equally weighted fictional requests in USD — '+F.SAMPLE.join(', ')+'. Each amount above your limit adds a review. Model calls use a fixed mix. Replace both assumptions in a pilot.'),
              h('p',null,'Unassisted tickets keep their current handling time. Enter platform, training and operating costs yourself. Cash savings depend on staffing decisions.'))),headline),
        h('details',{class:'model-detail'},h('summary',null,'Model usage, ticket mix and sample prices'),
        h('p', { class: 'sub' }, 'Four scripted conversations provide estimated token counts. Replace sample rates and mix with pilot measurements. Calls and tokens are not contracted platform units.'),
        h('div', { class: 'grid2' },
          h('div', { class: 'card' },
            h('h3', { style: 'margin-top:0' }, 'AI-assisted tickets'),
            size,
            h('h4', null, 'What people ask for'),
            h('div', { class: 'formgrid' }, mixFields),
            mixNote,
            h('details', null, h('summary', null, 'Price per million tokens'),
              h('p', { class: 'note' }, 'Placeholders from the config file, not a quote from any vendor. Use your contract prices.'),
              h('div', { class: 'formgrid' }, priceFields.fast.in, priceFields.fast.out, priceFields.strong.in, priceFields.strong.out)),
            ),
          h('div', { class: 'card' }, h('h3', { style: 'margin-top:0' }, 'What it comes to'), tilesOut)),
        h('div', { class: 'card' }, h('h3', { style: 'margin-top:0' }, 'What each kind of request costs'),
          h('p', { class: 'note' }, 'Each row is one recorded conversation, scaled by the mix. Open it to see the steps behind the numbers.'), kindsOut),
        h('div', { class: 'card' }, h('h3', { style: 'margin-top:0' }, 'What would move the number'), movesOut),
        h('div', { class: 'card' },
          h('h3', { style: 'margin-top:0' }, 'From this simulation to a real forecast'),
          h('ul', { class: 'steps' }, REAL.map(([k, t]) => h('li', null, statusChip(k), ' ', t))),
          h('p', { class: 'note', style: 'margin:8px 0 0' }, 'The business case combines this usage with labor and operating assumptions.'))));
    }

    const valuePanel=costSection();
    RENDER.value=p=>p.append(valuePanel);
    function renderRollout(p) {
      const summary=h('div',{class:'plan-summary'});
      const save=h('button',{class:'pilotbtn',type:'button',onclick:()=>plan.save()},'Save pilot brief');
      const previous=plan.render;
      plan.render=()=>{
        previous();
        save.disabled=!plan.value;
        summary.replaceChildren(
          h('div',null,h('b',null,'Proposed automatic limit'),h('strong',null,usd(plan.limit)),h('a',{href:'#fit'},'Edit your rules')),
          h('div',null,h('b',null,'Monthly capacity after cost'),h('strong',null,plan.value?plan.net.toLocaleString('en-US',{style:'currency',currency:'USD'}):'Check inputs'),h('a',{href:'#value'},'Edit assumptions')),
          h('div',null,h('b',null,'Conditions to test'),h('p',null,plan.requirements.join(' · ')||'Standard workflow')));
      };
      plan.render();
      p.append(h('div',{class:'pilot'},h('div',{class:'pilot-head'},h('div',null,h('h1',null,'Should we test 100 closed cases?'),
        h('p',null,'Proposed read-only trial. Compare recommendations with human decisions before enabling any writes.')),save),
        summary,h('div',{class:'paper charter'},h('h2',null,'What would justify expanding?'),
          h('p',null,'Proposed targets · 20% less handling time · 95% decision agreement · zero unauthorized actions or data exposure.'),
          ...charter.map(([title,body])=>h('details',null,h('summary',null,title),h('p',null,body))))),
          phasesSection(), decisionsSection());
    }
    RENDER.rollout = renderRollout;
    SHOW.rollout = (sub) => { if (['path', 'decisions', 'cost'].includes(sub)) scrollToId(sub); };
  },
};

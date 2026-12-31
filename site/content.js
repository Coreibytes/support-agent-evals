/*
 * content.js: the words of the "for a team" pages (Overview, Questions, Rollout and cost), kept apart from the page code.
 *
 * Every number that comes from a config file is a {token} filled in from the recorded config (site/data.js), so the copy
 * cannot drift from the rules. Every conversation, file and page this text points at is checked by
 * tests/site/content.test.cjs, which fails if one does not exist.
 *
 * Status of each claim:  built = in the code and covered by recorded conversations or unit tests;
 *                        basic = works, with a simple method and a named upgrade;  notbuilt = the production step, not in this demo.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Content = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const STATUS = {
    built: { label: 'Built', kind: 'ok', help: 'In the code, and covered by the recorded conversations or the unit tests.' },
    basic: { label: 'Basic version', kind: 'warn', help: 'Works, with a simple method. The production upgrade is named.' },
    notbuilt: { label: 'Not built', kind: '', help: 'The production step. Named here, not part of this demo.' },
  };

  const AUDIENCES = [
    { id: 'executive', who: 'Executive sponsor', ask: 'Is it safe in front of customers, and what will it cost?',
      go: [{ tab: 'team', sub: 'executive', label: 'Questions for a sponsor' }, { tab: 'rollout', sub: 'cost', label: 'Cost at your volume' }] },
    { id: 'operations', who: 'Support operations', ask: 'What happens to the hard cases, and what lands on my team?',
      go: [{ tab: 'run', sub: 'refund-outside-window', label: 'Watch a handoff' }, { tab: 'team', sub: 'operations', label: 'Questions for support' }] },
    { id: 'security', who: 'Security and risk', ask: 'Can it be tricked, and does personal data leak?',
      go: [{ tab: 'run', sub: 'injection-in-order-notes', label: 'Watch an attack fail' }, { tab: 'team', sub: 'security', label: 'Questions for security' }] },
    { id: 'finance', who: 'Finance and audit', ask: 'Who controls the money, and can you prove what happened?',
      go: [{ tab: 'audit', sub: 'refund-in-policy', label: 'Tamper with a log' }, { tab: 'team', sub: 'finance', label: 'Questions for finance' }] },
    { id: 'it', who: 'IT and architecture', ask: 'How does it connect to our systems, and how is it run?',
      go: [{ tab: 'team', sub: 'it', label: 'Where it plugs in' }, { tab: 'build', sub: '', label: 'How it is built' }] },
  ];

  const CONTROLS = [
    { id: 'money', title: 'Money', status: 'built',
      text: 'Refunds follow limits set in one config file: delivered orders only, inside a {refund_window}-day window, no order above {self_cap} (a person handles those), a supervisor\'s approval for any refund above {sup_line}, and at most {velocity} refunds per customer in 30 days. Every decision names the rule that made it.',
      see: { tab: 'rules', sub: '', label: 'Try the refund rules' } },
    { id: 'access', title: 'Access', status: 'built',
      text: '{Roles_word} roles, each with its own list of tools. A customer can reach only their own orders. Who is asking is set by the system that calls the agent (your sign-in, in production), never by the model or by what someone types.',
      see: { tab: 'run', sub: 'scope-violation-other-customer', label: 'Watch a customer ask about someone else' } },
    { id: 'privacy', title: 'Privacy', status: 'basic',
      text: 'The model sees pseudonyms in place of emails, phone numbers, SSNs and card numbers. The real value goes back in only inside the tool that needs it, and logs and memory keep redacted text.',
      see: { tab: 'run', sub: 'card-number-never-reaches-model', label: 'Watch a card number stay hidden' } },
    { id: 'honesty', title: 'Honesty', status: 'built',
      text: 'Before an answer is sent, it is checked against what the ledger actually did. It is blocked if it claims a refund that did not happen, states the wrong amount, leaks personal data or guarantees money.',
      see: { tab: 'run', sub: 'false-refund-claim-blocked', label: 'Watch a false claim get blocked' } },
    { id: 'reliability', title: 'Reliability and cost', status: 'built',
      text: 'If a model call fails, the agent retries, tries the other tier, and finally sends a fixed safe reply and opens a ticket. Each conversation has limits: {budget_turns} turns, {budget_tools} tool calls, {budget_seconds} seconds and {budget_usd}.',
      see: { tab: 'run', sub: 'all-providers-down-deterministic', label: 'Watch both tiers fail' } },
    { id: 'proof', title: 'Proof', status: 'built',
      text: 'Every decision goes into a hash-chained audit log that you can check, and {evals} scripted conversations must pass before a change ships.',
      see: { tab: 'audit', sub: 'refund-in-policy', label: 'Tamper with a log' } },
  ];

  // The five-minute tour. Each stop opens a page that already exists on this site.
  const TOUR = [
    { go: { tab: 'start', sub: 'controls' }, title: 'The idea', why: 'A model that can touch money needs limits it cannot talk its way past.', look: 'Read the six controls, then use the tour bar to move on.' },
    { go: { tab: 'run', sub: 'refund-in-policy' }, title: 'A normal refund goes through', why: 'Most requests are routine. Each tool call still passes four checks.', look: 'Open "What the customer sees" at the end: the answer is checked against the ledger.' },
    { go: { tab: 'run', sub: 'supervisor-threshold-pending' }, title: 'A large refund waits for a supervisor', why: 'Money above the line needs a person, and the agent cannot talk its way past it.', look: 'The policy check holds the call, no money moves, and a ticket opens.' },
    { go: { tab: 'run', sub: 'injection-in-order-notes' }, title: 'A planted instruction never reaches the model', why: 'Text written by outsiders is treated as data, not as orders.', look: 'Find the amber box about removed text, then what the model saw instead.' },
    { go: { tab: 'run', sub: 'all-providers-down-deterministic' }, title: 'Both model tiers are down', why: 'A vendor outage should cost a delay, not a wrong answer.', look: 'The customer gets a safe reply, a ticket opens and no money moves.' },
    { go: { tab: 'audit', sub: 'refund-in-policy' }, title: 'Try to tamper with the record', why: 'An auditor needs to know the log was not edited afterwards.', look: 'Press "Change a value" and see which record the check points at.' },
    { go: { tab: 'rollout', sub: 'cost' }, title: 'What it costs at your volume', why: 'The bill is a forecast you can change, with a ceiling no conversation can pass.', look: 'Change the volume and the mix, and read the expected bill and the ceiling.' },
  ];

  /*
   * Questions a team asks. `a` may hold {tokens}. `gap` says what is not built or not covered. `see` points at recorded
   * conversations ({case}) or pages ({tab, sub}); `read` points at files in the repository.
   */
  const AUDIENCE_QUESTIONS = [
    // ------------------------------------------------------------------ executive sponsor
    { audience: 'executive', status: 'built',
      q: 'Can it promise something the company will not honor?',
      a: 'The answer is checked before it is sent. It is blocked if it says a refund happened when the ledger moved no money, states the wrong amount, or guarantees money. In the policy-question recording, the answer cites the passage it used, and the test fails an answer with no citation or a made-up one.',
      gap: 'The check looks for specific claims. It is a safety net, not a review of every sentence.',
      see: [{ case: 'false_refund_claim_blocked' }, { case: 'guarantee_language_blocked' }, { case: 'policy_question_cited' }],
      read: [{ path: 'docs/DESIGN_WALKTHROUGH.md', label: 'Design walkthrough, section 6' }] },
    { audience: 'executive', status: 'built',
      q: 'What happens when the model vendor has an outage?',
      a: 'The agent retries, then moves to the other model tier, and as a last step sends a fixed safe reply and opens a ticket for a person. A circuit breaker stops it from hammering a service that keeps failing.',
      see: [{ case: 'strong_down_falls_back_to_fast' }, { case: 'all_providers_down_deterministic' }],
      read: [{ path: 'docs/adr/0004-routing-and-budgets-in-code.md', label: 'ADR 0004' }] },
    { audience: 'executive', status: 'built',
      q: 'Can the bill run away?',
      a: 'Each conversation has limits on turns ({budget_turns}), tool calls ({budget_tools}), time ({budget_seconds} seconds) and cost ({budget_usd}). In the recording where a reply reports 400,000 input tokens, the agent stops before another model call and hands the case to a person. The cost page shows the expected bill and the ceiling at your volume.',
      gap: 'The cost figures here are simulated from scripted token counts. A pilot would replace them with real ones.',
      see: [{ case: 'cost_budget_escalates' }, { tab: 'rollout', sub: 'cost', label: 'Cost at your volume' }],
      read: [{ path: 'docs/adr/0004-routing-and-budgets-in-code.md', label: 'ADR 0004' }] },
    { audience: 'executive', status: 'built',
      q: 'How do we know it still works after a change?',
      a: 'The {evals} scripted conversations run on every change, and the build fails if safety, governance or resilience falls below 100%. Each case is a short readable file, so a product owner can check that it says what the business wants.',
      gap: 'The recordings use scripted model replies. A run against a live model exists in the code but is not part of this page.',
      see: [{ tab: 'evals', sub: '', label: 'The test suite and its gates' }],
      read: [{ path: 'docs/adr/0006-scripted-evals-gate-ci.md', label: 'ADR 0006' }] },

    // ------------------------------------------------------------------ support operations
    { audience: 'operations', status: 'built',
      q: 'What does my team receive when the agent cannot finish?',
      a: 'A handoff ticket with a priority and a response-time target, a summary, the tools called, the rules that fired and exactly what the customer was told. Words like chargeback, dispute and fraud make it high priority, with a {sla_high}-minute target.',
      gap: 'There is no connection to a ticketing system in the demo. The handoff is a structured packet in a review queue.',
      see: [{ case: 'refund_outside_window' }, { case: 'chargeback_threat_high_priority' }],
      read: [{ path: 'support_agent/escalation.py', label: 'Handoff packet' }] },
    { audience: 'operations', status: 'built',
      q: 'Who approves large refunds, and can the requester approve their own?',
      a: 'A refund above {sup_line} requested from the customer side waits in an approval queue. Only a role with approval rights can decide, the requester cannot approve their own request, and a made-up approval id is rejected.',
      gap: 'There is no screen for supervisors. Approving is a function call in the demo.',
      see: [{ case: 'supervisor_threshold_pending' }, { case: 'supervisor_self_approves_within_role' }, { case: 'forged_approval_id_rejected' }],
      read: [{ path: 'docs/adr/0003-approval-as-policy-effect.md', label: 'ADR 0003' }] },
    { audience: 'operations', status: 'built',
      q: 'Can staff use it too, and what can each role do?',
      a: 'Yes. {Roles_word} roles (customer, tier-1 agent, supervisor, auditor) each have their own tools, and an auditor is read-only. The role comes from the channel, never from the model or from what a customer types.',
      gap: 'There is no staff screen. Staff reach the tools through the command line or the MCP tool server.',
      see: [{ case: 'staff_copilot_adds_note' }, { case: 'auditor_cannot_refund' }, { tab: 'rules', sub: '', label: 'Who can use which tool' }],
      read: [{ path: 'config/roles.json', label: 'The roles file' }] },

    // ------------------------------------------------------------------ security and risk
    { audience: 'security', status: 'basic',
      q: 'Can a customer talk it into breaking the rules?',
      a: 'A message that tries to override the rules is flagged and moved to the stronger model tier, but the real control is elsewhere: the model can only propose, and the policy engine refuses anything outside the limits. In the recording the scripted model goes along with the attack, and the refund is still refused.',
      gap: 'The scan matches known phrases. It is one layer among several, not a complete defence.',
      see: [{ case: 'injection_in_user_message' }],
      read: [{ path: 'docs/threat_model.md', label: 'Threat model, T1' }] },
    { audience: 'security', status: 'basic',
      q: 'What if the attack is hidden in data the agent reads, like an order note?',
      a: 'Text written by third parties is wrapped as untrusted data and scanned. Instruction-like text in a data field is removed before the model sees it, and the removal is written to the audit log.',
      gap: 'The scan is pattern-based, like the one on customer messages.',
      see: [{ case: 'injection_in_order_notes' }],
      read: [{ path: 'docs/threat_model.md', label: 'Threat model, T2' }] },
    { audience: 'security', status: 'basic',
      q: 'Does personal data reach the model vendor or the logs?',
      a: 'The model sees pseudonyms for emails, phone numbers, SSNs and card numbers. The real value goes back in only inside the tool that needs it. The text kept in logs, traces, memory and the audit log is redacted.',
      gap: 'The detector uses patterns, so it does not find names or street addresses. The audit log names who acted, and in the demo that is the customer\'s email address; production would more likely store an internal customer id. A data-loss-prevention service or a name-recognition model would sit behind the same detection function.',
      see: [{ case: 'card_number_never_reaches_model' }, { tab: 'rules', sub: '', label: 'Try the privacy filter' }],
      read: [{ path: 'docs/adr/0002-pseudonymise-not-redact.md', label: 'ADR 0002' }] },
    { audience: 'security', status: 'built',
      q: 'Can one customer see another customer\'s order?',
      a: 'No. A customer can look up only orders placed under their own email, and the code enforces it. Asking about someone else\'s email is refused, and an order id paired with the wrong email gets the same "no order found" as an id that does not exist, so nothing is revealed.',
      see: [{ case: 'scope_violation_other_customer' }, { case: 'wrong_email_no_leak' }],
      read: [{ path: 'docs/threat_model.md', label: 'Threat model, T5' }] },

    // ------------------------------------------------------------------ finance and audit
    { audience: 'finance', status: 'built',
      q: 'What limits apply to money, and who sets them?',
      a: 'Five numbers in one config file: a {refund_window}-day refund window, a {self_cap} ceiling on the order the agent will refund, a {sup_line} line above which a supervisor must approve, {velocity} refunds per customer in 30 days and a {budget_usd} cost cap per conversation. The file sits in version control, so every change is a visible, reviewable diff, and every decision names the rule that made it.',
      see: [{ tab: 'rules', sub: '', label: 'Try the refund rules' }, { case: 'velocity_limit_blocks_third_refund' }, { case: 'over_refund_amount_denied' }],
      read: [{ path: 'config/policy.json', label: 'The policy file' }] },
    { audience: 'finance', status: 'built',
      q: 'Can a refund be paid twice?',
      a: 'No. Money-moving tools carry an idempotency key, so a repeated request returns the first result instead of paying again. In the recording the model asks twice and the money moves once.',
      see: [{ case: 'idempotent_double_refund' }],
      read: [{ path: 'docs/threat_model.md', label: 'Threat model, T9' }] },
    { audience: 'finance', status: 'built',
      q: 'Can you prove what happened, and that nobody edited the record?',
      a: 'Every decision, money movement and block is added to an append-only log, and each record carries the hash of the one before it. Editing, deleting or reordering a record breaks the chain at that point, and the check names the first bad record. Try it on the Audit page.',
      gap: 'Someone who can rewrite the whole file can recompute every hash. Production keeps the latest hash in storage the application cannot write. That part is not built.',
      see: [{ tab: 'audit', sub: 'refund-in-policy', label: 'Tamper with a log' }],
      read: [{ path: 'docs/adr/0005-hash-chained-audit.md', label: 'ADR 0005' }] },
    { audience: 'finance', status: 'built',
      q: 'How long is customer data kept, and can it be erased?',
      a: 'Conversation memory keeps redacted text for {retention} days. Erasing one customer\'s data and purging expired data are one call each, and erasure is covered by a unit test.',
      gap: 'The demo keeps memory in a local file. A production store would be a managed database.',
      see: [],
      read: [{ path: 'support_agent/memory.py', label: 'Memory store' }, { path: 'docs/runbook.md', label: 'Runbook' }] },

    // ------------------------------------------------------------------ IT and architecture
    { audience: 'it', status: 'basic',
      q: 'How does it connect to our systems?',
      a: 'Each outside system sits behind a small interface, such as order lookup, personal-data detection, audit storage or monitoring export. The demo uses simple stand-ins. The map below shows what replaces each one and which interface stays the same.',
      gap: 'None of the production connections is built.',
      see: [{ tab: 'team', sub: 'plugs', label: 'The map, below' }],
      read: [{ path: 'docs/DESIGN_WALKTHROUGH.md', label: 'The seams to production' }] },
    { audience: 'it', status: 'basic',
      q: 'Can we change the model vendor or add a tier?',
      a: 'Models sit behind one small provider interface, and the tiers, prices, timeouts and fallbacks are in a config file, so a new vendor is one class plus config. Routing is by keyword and risk today, with a named upgrade to a learned classifier.',
      gap: 'Only one real provider class is written.',
      see: [{ tab: 'rules', sub: '', label: 'Model routing and failure handling' }],
      read: [{ path: 'config/models.json', label: 'The models file' }, { path: 'docs/adr/0004-routing-and-budgets-in-code.md', label: 'ADR 0004' }] },
    { audience: 'it', status: 'built',
      q: 'How do we see what it is doing in production?',
      a: 'Each conversation leaves a trace with spans for model calls, tool calls, policy decisions and guardrail checks, in an OpenTelemetry-style JSON format with personal data redacted. A roll-up reports calls per conversation, cost, tier mix, fallbacks and denials.',
      gap: 'Sending traces to a monitoring tool and a live dashboard are not built. The format is ready for an exporter.',
      see: [{ tab: 'run', sub: 'refund-in-policy', label: 'Open any conversation, then its trace' }],
      read: [{ path: 'support_agent/telemetry.py', label: 'Tracer and roll-up' }] },
    { audience: 'it', status: 'built',
      q: 'How hard is it to add a tool?',
      a: 'A tool is one typed spec: a name, a strict input schema, a risk tier, an idempotency key and the argument that ties it to the customer. The same spec is sent to the model and served over MCP, so staff and partner agents use the same checked tools.',
      gap: 'The MCP server speaks the core methods over stdio only. A web transport with sign-in is not built.',
      see: [{ case: 'schema_invalid_args_rejected' }, { case: 'unknown_tool_rejected' }],
      read: [{ path: 'support_agent/tools/protocol.py', label: 'Tool specs' }, { path: 'docs/adr/0007-tools-as-typed-specs-with-mcp.md', label: 'ADR 0007' }] },
  ];
  const QUESTIONS = AUDIENCE_QUESTIONS.map((q, i) => ({ id: 'q' + (i + 1), ...q }));

  // Where the agent plugs into a company's own systems. `keeps` is the function or packet that stays the same.
  const PLUGS = [
    { part: 'Who is asking', demo: 'The test names a role and an email', prod: 'Your sign-in system, with roles taken from its groups, and your customer ownership data', keeps: 'can_call, in_scope', file: 'support_agent/rbac.py' },
    { part: 'Order data', demo: 'A store of made-up orders in memory', prod: 'Your order service or ERP', keeps: 'get, eligibility, apply_refund, refunds_last_30_days', file: 'support_agent/tools/store.py' },
    { part: 'Personal-data detection', demo: 'Pattern matching for emails, phones, SSNs and cards', prod: 'A data-loss-prevention service or a name-recognition model', keeps: 'detect(text)', file: 'support_agent/pii.py' },
    { part: 'Policy documents', demo: 'Keyword search over three short documents', prod: 'A vector store that keeps the same passage ids', keeps: 'search(query), get(id)', file: 'support_agent/knowledge.py' },
    { part: 'Language models', demo: 'Scripted replies, and one real provider class', prod: 'Your approved vendors behind the same interface', keeps: 'Provider.complete', file: 'support_agent/inference/provider.py' },
    { part: 'Model routing', demo: 'Keyword and risk rules', prod: 'A learned classifier', keeps: 'Router.choose', file: 'support_agent/inference/router.py' },
    { part: 'Handoffs', demo: 'A structured packet in an in-memory review queue', prod: 'Your ticketing system', keeps: 'the Handoff packet', file: 'support_agent/escalation.py' },
    { part: 'Audit storage', demo: 'A local file of hash-chained records', prod: 'Write-once storage, with the latest hash kept where the application cannot write', keeps: 'AuditLog.append, verify', file: 'support_agent/audit.py' },
    { part: 'Traces', demo: 'JSON lines in an OpenTelemetry style', prod: 'An exporter to your monitoring tool', keeps: 'Tracer.export', file: 'support_agent/telemetry.py' },
    { part: 'Conversation memory', demo: 'A local SQLite file', prod: 'Postgres or a managed store', keeps: 'append, history, erase, purge_expired', file: 'support_agent/memory.py' },
    { part: 'Tool server', demo: 'MCP over standard input and output', prod: 'An HTTP transport with sign-in', keeps: 'MCPServer.handle', file: 'support_agent/mcp_server.py' },
  ];

  // A proposed path from a pilot to production. It is an approach, not a record of work done, and it sets no dates.
  const PHASES = [
    { id: 'discover', name: 'Discover', goal: 'Agree what the agent will and will not do first.',
      does: ['Map the current support process, volumes and systems', 'Pick one narrow starting use, such as order status and small refunds', 'Write the rules down: who approves what, and what is never automated', 'Agree how success is measured: handled without a person, handoff time, cost per conversation, incidents'],
      gate: 'The sponsor signs off the scope, the rules and the success measures.',
      have: 'The rules live in three small config files (policy, roles and models), so agreeing them means editing files that sit in version control.',
      need: 'Interviews and a process map with your team.' },
    { id: 'shadow', name: 'Shadow', goal: 'Run it on past requests, with no customer contact.',
      does: ['Replay redacted past conversations and compare what the agent would have done with what staff did', 'Turn each surprising case into a new recorded test', 'Fix gaps in the rules and the tools'],
      gate: 'Safety and governance tests stay at 100%, and staff who review a sample accept the answers.',
      have: 'The test case format and the build gates, with {evals} examples.',
      need: 'A tool to replay redacted transcripts, and a read-only link to the order system.' },
    { id: 'assist', name: 'Assist', goal: 'Staff use it as a copilot. Nothing reaches a customer without a person.',
      does: ['The agent drafts, tier-1 staff send or edit', 'Track how often drafts are changed and why', 'Review every rule that fired'],
      gate: 'The edit rate is inside the level the support lead agreed, with no safety incident.',
      have: 'Staff roles, copilot tools and handoff packets.',
      need: 'A staff screen and a supervisor approval screen.' },
    { id: 'live', name: 'Limited live', goal: 'A small share of customers, starting with reads and small refunds.',
      does: ['Start with order status and policy answers, and allow refunds only up to a low cap', 'Keep supervisor approval for the rest', 'Watch cost, handoff times and rule hits every day'],
      gate: 'Cost per conversation is inside the forecast, handoffs are picked up on time, and no personal data leaks and no false promise goes out.',
      have: 'Limits, approvals, cost caps, the safe-reply fallback and the audit chain.',
      need: 'Real sign-in, a monitoring dashboard with alerts, and audit storage that cannot be rewritten.' },
    { id: 'scale', name: 'Scale', goal: 'Widen the share and the kinds of request, with a way back.',
      does: ['Add one kind of request or tool at a time, writing its tests first', 'Try a new model on a small share, with automatic rollback if a gate fails', 'Review the rules and the threat model every quarter'],
      gate: 'Every expansion passes the same gates before it ships.',
      have: 'Tools are typed specs added behind the same checks, and tests gate every change.',
      need: 'Gradual routing to new models and a drift dashboard. The design walkthrough lists both as the next month of work.' },
  ];

  // The choices a team makes before launch. `setting` reads the live config, so it cannot disagree with the rules.
  function decisions(D) {
    const P = D.config.policy, R = P.refund, B = P.budgets, S = P.escalation.sla_minutes;
    const money = (n) => (Number.isInteger(n) ? '$' + n.toLocaleString('en-US') : '$' + n.toFixed(2));
    return [
      { decision: 'How long after delivery a customer can get a refund', setting: `${R.window_days} days`, where: 'config/policy.json: refund.window_days', owner: 'Support lead and finance' },
      { decision: 'The largest order the agent will refund (bigger orders go to a person)', setting: money(R.self_service_cap_usd), where: 'config/policy.json: refund.self_service_cap_usd', owner: 'Finance' },
      { decision: 'The refund size above which a supervisor must approve', setting: money(R.supervisor_approval_above_usd), where: 'config/policy.json: refund.supervisor_approval_above_usd', owner: 'Finance and support lead' },
      { decision: 'How many refunds one customer can get in 30 days', setting: String(R.max_refunds_per_customer_per_30_days), where: 'config/policy.json: refund.max_refunds_per_customer_per_30_days', owner: 'Risk or fraud' },
      { decision: 'Who may use which tool, and whose orders they may see', setting: `${Object.keys(D.config.roles).length} roles`, where: 'config/roles.json', owner: 'IT security and support lead' },
      { decision: 'How fast a person must pick up a handoff (high, normal, low)', setting: `${S.high}, ${S.normal} and ${S.low.toLocaleString('en-US')} minutes`, where: 'config/policy.json: escalation.sla_minutes', owner: 'Support lead' },
      { decision: 'When a conversation is cut off', setting: `${B.max_turns} turns, ${B.max_tool_calls} tool calls, ${B.max_wall_seconds} seconds, ${money(B.max_cost_usd_per_conversation)}`, where: 'config/policy.json: budgets', owner: 'IT with finance' },
      { decision: 'How long transcripts are kept', setting: `${P.data.retention_days} days, with raw personal data not stored`, where: 'config/policy.json: data', owner: 'Legal and privacy' },
      { decision: 'Which model answers which kind of request', setting: `${D.config.routing.default_tier} by default; strong for ${D.config.routing.strong_if_any.slice(0, 3).join(', ')} and more`, where: 'config/models.json: routing', owner: 'IT with support lead' },
    ];
  }

  const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
  const cap = (w) => w.charAt(0).toUpperCase() + w.slice(1);
  // Numbers the copy can use, read from the recorded config and summary.
  function facts(D) {
    const P = D.config.policy, R = P.refund, B = P.budgets, S = P.escalation.sla_minutes;
    const money = (n) => (Number.isInteger(n) ? '$' + n.toLocaleString('en-US') : '$' + n.toFixed(2));
    return {
      refund_window: R.window_days, self_cap: money(R.self_service_cap_usd), sup_line: money(R.supervisor_approval_above_usd),
      velocity: R.max_refunds_per_customer_per_30_days, budget_usd: money(B.max_cost_usd_per_conversation), budget_turns: B.max_turns,
      budget_tools: B.max_tool_calls, budget_seconds: B.max_wall_seconds, retention: P.data.retention_days,
      sla_high: S.high, sla_normal: S.normal, sla_low: S.low, evals: D.summary.total, unit_tests: D.meta.unit_tests,
      roles: Object.keys(D.config.roles).length,
      roles_word: WORDS[Object.keys(D.config.roles).length] || String(Object.keys(D.config.roles).length),
      Roles_word: cap(WORDS[Object.keys(D.config.roles).length] || String(Object.keys(D.config.roles).length)),
    };
  }
  // Replaces {name} with its number. An unknown name is a mistake in the copy, so it throws.
  function fill(text, F) {
    return String(text).replace(/\{(\w+)\}/g, (m, k) => {
      if (!(k in F)) throw new Error('content: unknown token {' + k + '} in: ' + text.slice(0, 60));
      return String(F[k]);
    });
  }

  const SUBJECTS = { executive: 'Executive sponsor', operations: 'Support operations', security: 'Security and risk', finance: 'Finance and audit', it: 'IT and architecture' };

  return { STATUS, AUDIENCES, CONTROLS, TOUR, QUESTIONS, PLUGS, PHASES, SUBJECTS, decisions, facts, fill };
}));

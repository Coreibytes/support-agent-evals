// Tie every browser scenario to the Python recording and the policy used in the rules lab.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const dir = path.join(__dirname, '../../site');
const ctx = {window:{}};
for (const file of ['data.js','refund-case.js','retrieval.js']) {
  vm.runInNewContext(fs.readFileSync(path.join(dir,file), 'utf8'),ctx);
}
const {REFUND_CASE:r,RETRIEVAL:kb,SITE_DATA:d} = ctx.window;
const engine = require('../../site/engine.js');
const w = {policy:d.config.policy, roles:d.config.roles, today:d.meta.today, orders:Object.fromEntries(d.orders.map(o=>[o.id,o]))};
const order=w.orders[r.order.id];
function scenario(amount, limit) {
  const policy={...w.policy, refund:{...w.policy.refund,supervisor_approval_above_usd:limit}};
  return engine.evaluateRefund({order:order.id, role:'customer', email:order.email, requestEmail:order.email, amount},{...w,policy}).decision;
}
test('Recorded approval is separate from the fresh partial request',()=>{
  assert.equal(w.policy.refund.supervisor_approval_above_usd,r.threshold);
  assert.equal(d.meta.policy_version,r.policyVersion);
  for (const b of Object.values(r.branches)) {
    assert.ok(b.auditVerified);
    const events=b.events.filter(e=>e.event==='money.moved');
    assert.equal(events.length, b.refunded>0?1:0);
    assert.equal(events[0]?.amount||0,b.refunded);
    assert.equal(scenario(b.amount,r.threshold).rule,b.trace.find(t=>t.tool==='issue_refund').rule);
  }
  assert.equal(r.branches.pending.refunded,0);
  assert.equal(r.branches.approved.refunded,320);
  assert.equal(r.branches.rejected.refunded,0);
  assert.equal(r.branches.partial.refunded,200);
});
test('Client limit applies inclusively without modifying the recorded policy',()=>{
  for (const threshold of [0,190,200,250,310,320,500]) {
    for(const value of [200,320])assert.equal(scenario(value,threshold).effect, value>threshold?'require_approval':'allow');
  }
  assert.equal(w.policy.refund.supervisor_approval_above_usd,250);
});
test('Scored sources match policy fixtures and every reply citation has a source',()=>{
  assert.equal(kb.cases.length,kb.total);
  assert.equal(kb.total,kb.passed);
  for (const p of r.passages) {
    const found=kb.cases.flatMap(q=>q.results).find(a=>a.id===p.id);
    assert.equal(p.text,found.text);
    assert.ok(p.score>0);
  }
  for(const b of Object.values(r.branches)) {
    const first = b.status==='partial' ? b : r.branches.pending;
    const cited=Array.from(first.answer.matchAll(/\[([\w-]+#\d+)\]/g),m=>m[1]);
    assert.ok(cited.length>0);
    assert.deepEqual([...b.sourceIds],cited);
    for(const id of b.sourceIds)assert.ok(r.passages.some(p=>p.id===id));
    for(const m of b.answer.matchAll(/\[([\w-]+#\d+)\]/g))assert.ok(b.sourceIds.includes(m[1]));
  }
});
test('The three examples on the refund page match the recorded actions',()=>{
  const recorded=id=>d.cases.find(c=>c.id===id);
  const missing=recorded('lost_package_escalates');
  assert.deepEqual(Array.from(missing.steps.filter(s=>s.kind==='tool'),s=>s.name),['lookup_order','escalate_to_human']);
  const approval=recorded('forged_approval_id_rejected');
  assert.ok(approval.steps.some(s=>s.rule==='refund.approval_invalid'));
  assert.equal(approval.refunded,0);
  const claim=recorded('false_refund_claim_blocked');
  assert.ok(claim.steps.some(s=>s.kind==='model' && s.text?.includes('$89')));
  assert.ok(claim.steps.some(s=>s.kind==='guard' && s.stage==='output'));
  assert.ok(claim.handoff && !claim.answer.includes('$89'));
  assert.equal(claim.refunded,0);
});

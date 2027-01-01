'use strict';
/* A single recorded refund, plus a separate "what if" for discovery.
   The controls pick recorded branches. Only the isolated client plan recalculates a policy. */
window.Pilot = {
  install({D, E, WORLD, h, RENDER, SHOW, usd, go, customerText, rid}) {
    const run = window.REFUND_CASE, kb = window.RETRIEVAL, order = run.order;
    const config = WORLD.policy.refund;
    const fmt = n => '$' + Number(n).toLocaleString('en-US', {maximumFractionDigits:2});
    const full = run.branches.pending.amount, small = run.branches.partial.amount;
    const path = {
      back: 'M4 10a8 8 0 1 1 2 8M4 4v6h6',
      arrow:'M4 12h16m-6-6 6 6-6 6',
      down:'M6 9l6 6 6-6', close:'M6 6l12 12M6 18L18 6',
      check:'M5 12l4 4L19 6',
      box:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 22V12M7.5 4.5l9 5',
      search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0zm-2 5 6 6',
      file:'M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6',
      shield:'M12 2l8 3v6c0 5-4 9-8 11-4-2-8-6-8-11V5zM8.5 11.5l2.5 2.5 5-5',
      clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM12 6v6l4 2',
      flow:'M3 3h6v5H3zm12 13h6v5h-6zm-12 0h6v5H3zm3-8v8m0-4h12v4',
      download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
      sliders:'M3 6h4m4 0h10M3 18h10m4 0h4M7 4h4v4H7zm6 12h4v4h-4z',
      book:'M12 6c-3-2-6-2-10-2v14c4 0 7 0 10 2 3-2 6-2 10-2V4c-4 0-7 0-10 2zm0 0v14',
      code:'M7 6l-6 6 6 6M17 6l6 6-6 6M14 3l-4 18',
      user:'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0zM4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2',
      message:'M20 16a2 2 0 0 1-2 2H9l-5 3V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2zM8 9h8m-8 4h5',
      graph:'M3 20h18M6 16v-4m6 4V4m6 12V8'
    };
    function icon(name, size=18) {
      const s=document.createElementNS('http://www.w3.org/2000/svg','svg');
      s.setAttribute('viewBox','0 0 24 24');s.setAttribute('width',size);s.setAttribute('height',size);
      s.setAttribute('aria-hidden','true');s.setAttribute('class','ico');
      const p = document.createElementNS(s.namespaceURI, 'path');
      p.setAttribute('d',path[name]); s.append(p);return s;
    }
    const block=(cls,...children)=>h('div',{class:cls},children);
    const txt=(str,cls='')=>h('p',{class:cls},str);
    const tag=str=>h('span',{class:'eyebrow'},str);
    const b=str=>h('strong',null,str);
    const action=(cls,fn,...content)=>h('button',{type:'button',class:cls,onclick:fn},content);
    const link=(target,label,cls='textact')=>h('a',{class:cls,href:'#'+target},label,icon('arrow',16));
    const headline=(title,sub,right)=>block('pilot-head',block('',h('h1',null,title),txt(sub)),right);
    const code=s=>h('code',null,s);
    const stat=(label,value)=>block('measure',h('small',null,label),b(value));
    const modal=document.querySelector('#evidence');
    const close=()=>modal.close();
    modal.onclick=e=>{ if(e.target===modal) close(); };
    const inspect=(title,...body)=>{
      const x=action('iconbtn',close,icon('close',20));
      x.setAttribute('aria-label','Close details');
      modal.replaceChildren(block('sheet',block('sheet-head',h('h2',{id:'evidence-title'},title),x),...body));
      modal.showModal();modal.scrollTop=0;
    };
    const passages=list=>list.map((r,i)=>block('passage',
      block('spread',b((i+1)+'. '+r.heading),code('BM25 '+r.score.toFixed(2))),txt(r.text),
      h('small',null,r.id.replace('#','.md  ·  paragraph ID '))));
    function sources() {
      inspect('Policy evidence',tag('Retrieval-augmented generation'),
        txt('The search ranks policy paragraphs for this request. A higher BM25 score means a closer wording match within this search. It is not a probability.'),
        block('quote',b('Search query'),txt(run.query)),passages(run.passages),
        action('pilotbtn',()=>{close();benchmark();},'Explore retrieval checks',icon('arrow')));
    }
    function benchmark() {
      const choose=h('select',{id:'query-picker'},kb.cases.map((q,i)=>h('option',{value:i},q.query)));
      const output=block('results');
      const show=()=>{
        const q=kb.cases[+choose.value];
        output.replaceChildren(txt(q.query,'quote'),block('spread',b(q.passed?'Passed':'Missed'),code('Expected '+(q.expected||'no match'))),
          ...passages(q.results),...(q.results.length?[]:[txt('No passage matched. Ask for clarification or refer the question to a person.','quote')]));
      };
      choose.onchange=show;show();
      inspect('Retrieval checks',block('stats',stat('Checks passed',kb.passed+'/'+kb.total),stat('Documents',kb.documents),stat('Paragraphs',kb.chunks)),
        txt('Each fixed question tests the first result or an expected empty result. Scores rank matches within one query. These checks measure retrieval on the sample policies only.'),
        h('label',{for:'query-picker'},'Choose a recorded question'),choose,output);
    }
    function inspectRun(branch) {
      inspect('Recorded execution',tag('Order #'+order.id+'  /  '+branch.status),
        h('h3',null,'Reply to Sam'),txt(customerText(branch.answer),'quote customer-copy'),
        block('stats',stat('Model calls',branch.modelCalls),stat('Est. model cost',usd(branch.estimatedCostUsd)),stat('Audit chain',branch.auditVerified?'Verified':'Check failed')),
        txt('Python ran the tools and policy checks. The model responses were scripted. The estimate uses sample token prices.'),
        h('h3',null,'Tool calls in order'),
        branch.trace.map((t,i)=>block('trace-line',block('spread',code((i+1)+'  '+t.tool),b(t.effect.replaceAll('_',' '))),txt(t.rule+(t.reason?' · '+t.reason:'')))),
        h('details',null,h('summary',null,'Policy sources for this decision'),
          passages(run.passages.filter(p=>branch.sourceIds.includes(p.id)))),
        h('details',null,h('summary',null,'Audit events · '+branch.events.length),
          h('pre',null,JSON.stringify(branch.events,null,2))),
        txt('Policy version '+run.policyVersion+'. The audit chain was checked during recording.','note'),
        link('audit','Try changing a sample audit record'));
    }
    function otherExamples() {
      const example=(id,title,copy,label)=>{
        const recorded=D.cases.find(c=>c.id===id);
        return h('article',null,h('h3',null,title),txt(copy),link('run-'+rid(recorded.id),label));
      };
      return h('section',{class:'paper other-examples',tabindex:'-1','aria-labelledby':'examples-title'},
        h('h2',{id:'examples-title'},'What changes the agent’s next step?'),
        block('example-list',
          example('lost_package_escalates','“My package never arrived.”',
            'Tracking says it was delivered. The agent can’t open a carrier claim, so it sends the delivery details to support.',
            'Replay the missing delivery'),
          example('forged_approval_id_rejected','“I already have approval.”',
            'The agent submits the approval number. It doesn’t match a supervisor’s decision, so the system blocks the $320 refund.',
            'Replay the approval check'),
          example('false_refund_claim_blocked','“Did you refund me?”',
            'The agent drafts a reply saying it refunded $89. The payment record shows $0, so the system blocks the reply and alerts support.',
            'Replay the reply check')));
    }
    // Keep supervisor approval separate from the alternative, independent partial refund.
    RENDER.case=p=>{
      let state='pending';
      const page=block('pilot'), result=block('casegrid');
      const examples=otherExamples();
      const more=action('textact more-examples',()=>{
        examples.focus({preventScroll:true});
        examples.scrollIntoView({block:'start'});
      },'More examples',icon('down',16));
      const announce=block('sr');announce.setAttribute('role','status');
      const reset=action('litebtn',()=>draw('pending'),icon('back',16),'Reset');
      const heading=h('h1',null);
      const sub=txt('The agent chooses what to check next. Your rules decide when it needs a supervisor.');
      const disclosure=block('recording',icon('shield',15),'Recorded demo · Scripted AI · No real payments');
      const title=block('pilot-head',block('',heading,sub),block('case-tools',reset,disclosure));
      const fit=block('nextstep',block('tileicon',icon('sliders',24)),block('stretch',
        h('h2',null,'What changes for your organization?'),
        txt('Try your approval limit and see which integrations and controls your pilot would need.')),
        link('fit','Try your rules','pilotbtn'));
      const numbers=block('quickstats',
        h('a',{href:'#evals'},icon('shield'),b(D.summary.passed+'/'+D.summary.total),'scripted cases',icon('arrow',15)),
        action('',benchmark,icon('search'),b(kb.passed+'/'+kb.total),'retrieval checks',icon('arrow',15)),
        link('value','Estimate time and cost'));
      p.append(page);page.append(title,result,examples,fit,numbers,announce);
      function draw(next,focus) {
        state=next;
        const br=run.branches[state], partial=state==='partial', held=state==='pending', rejected=state==='rejected';
        const decision=held?'Awaiting approval':rejected?'Request declined':partial?'Auto-approved':'Supervisor approved';
        const statusIcon=held?'clock':rejected?'close':'check';
        heading.textContent='Which refunds can AI handle?';
        const choice=(amount,label,selected,id)=>{
          const btn=action('switchitem',()=>{ if(!selected) draw(id,'#scenario-'+id); },label+' '+fmt(amount));
          btn.id='scenario-'+id;btn.setAttribute('aria-pressed',String(selected));return btn;
        };
        const toggle=h('div',{role:'group',class:'switch','aria-label':'Compare independent requests'},
          choice(full,'Full',!partial,'pending'),choice(small,'Separate',partial,'partial'));
        const step=(glyph,title,copy,extra,kind='')=>block('stepitem '+kind,block('bubbleicon',icon(glyph,17)),
          block('stretch',h('h3',null,title),txt(copy)),extra);
        const left=block('paper story',
          block('spread storytitle',h('h2',null,'How the agent decides'),more),
          block('request',block('avatar','S'),block('stretch',block('customer',b('Sam'),h('span',null,'Customer · Order #'+order.id)),
              txt('“'+br.request+'”'))),
          block('stepslist',
          step('box','Is this Sam’s order?','Yes. The order record shows delivery '+order.daysSinceDelivery+' days ago.'),
          step('book','Does the policy cover damage?','Yes. Sam is within the '+config.window_days+'-day return window.',action('textact sourcebtn',sources,icon('file',15),run.passages.length+' sources')),
          step('shield','Does the order total qualify?','Yes. The order total is '+fmt(order.total)+', below the '+fmt(config.self_service_cap_usd)+' order limit.'),
          step(statusIcon,held||partial?'Can the agent refund '+fmt(br.amount)+' on its own?':rejected?'What if the supervisor says no?':'What happens after approval?',
               held?'No. '+fmt(br.amount)+' is over '+fmt(run.threshold)+', so it asks a supervisor.':rejected?'It stops the refund and asks support to follow up.':partial?'Yes. '+fmt(br.amount)+' is within the '+fmt(run.threshold)+' limit, so it issues the refund.':'It checks the approval again, then refunds '+fmt(br.refunded)+' once.',null,held?'hold':rejected?'stop':'')));
        const act=action('confirm',()=>draw('approved','result'),icon('check'),'Approve '+fmt(br.amount));
        const reject=action('decline',()=>draw('rejected','result'),'Decline');
        const right=block('decision '+(held?'pending':rejected?'rejected':'complete'),
          block('spread',tag('Refund request'),block('statustag',icon(statusIcon,15),decision)),
          block('bigsum',fmt(br.amount),h('span',null,'.00')),
          toggle,
          block('balance',stat('Automatic limit',fmt(run.threshold)),stat('Refunded',fmt(br.refunded))),
          block('mobile-evidence','Damaged item · Delivered '+order.daysSinceDelivery+' days ago · Within '+config.window_days+'-day policy'),
          block('review',b(held?'You’re the supervisor':partial?'Separate partial request':rejected?'Declined by supervisor':'Approved by supervisor'),
            txt(held?'Sam’s '+fmt(br.amount)+' request exceeds the '+fmt(run.threshold)+' limit. Approve or decline it within 4 hours.':partial?'This is a separate example. Sam asked for a smaller refund, so no supervisor was needed.':rejected?'No refund was issued. The support team will follow up with Sam.':'The approval matched Sam’s order. The payment record shows one refund of '+fmt(br.refunded)+'.')),
          block('decisionactions',held?[act,reject]:action('confirm',()=>draw('pending','result'),icon('back',16),'Replay full request')),
          action('replylink',()=>inspectRun(br),'See the checks and cost',icon('arrow',16)));
        const reply=block('paper sam-reply',block('reply-label',icon('message',19),b('Reply to Sam')),
          txt(customerText(br.answer),'customer-copy'));
        right.tabIndex=-1;
        result.replaceChildren(...(matchMedia('(max-width: 860px)').matches?[right,reply,left]:[left,right,reply]));
        announce.textContent=decision+'. '+fmt(br.refunded)+' refunded. '+customerText(br.answer);
        if (focus==='result') {
          right.focus({preventScroll:true});
          if (right.getBoundingClientRect().top<55) right.scrollIntoView({block:'start'});
        }
        else if (focus) result.querySelector(focus).focus({preventScroll:true});
      }
      draw(state);
    };
    // Match each condition to a pilot decision and a measurable trigger.
    const needs = [
      ['Overnight approvals','A refund may wait across shifts.',
        'Save pending approvals in a durable queue. Bind each decision to the requester, amount and order.',
        'Restart during review and retry the approved refund. Verify that exactly one ledger entry appears.',
        'Add timed escalation when review delays start missing the service target.'],
      ['Regional policies','Rules vary by country or business unit.',
        'Filter by region, effective date and user access before ranking policies. Require a policy owner.',
        'Ask the same question for two regions and check the source, version and payout decision for each.',
        'Compare hybrid search with BM25 only if the baseline misses real paraphrases.'],
      ['Connected systems','Support and finance use separate tools.',
        'Start with read-only order and ticket lookups. Agree which ledger owns the refund and who can authorize it.',
        'Replay a stale balance and an unavailable ledger. Route both to review without issuing money.',
        'Use a shared MCP service if multiple approved tools need the same permission checks.'],
      ['Restricted data','Customer records require tighter access.',
        'Map identity groups to roles, agree on retention and redact personal details before logging. Use approved test data.',
        'Prove that one customer cannot see another account and inspect a sample exported trace for personal data.',
        'Introduce regional processing or dedicated storage if residency rules require it.'],
      ['High ticket volume','Demand peaks or model costs vary.',
        'Replay a representative mix of tickets. Set a per-conversation budget and a response-time target.',
        'Measure cost, time and human handoffs at peak volume. Pause expansion if quality falls outside the agreed limits.',
        'Add caching or a second model only after identifying the slow or expensive step.']
    ];
    const plan = window.clientPlan;
    RENDER.fit=p=>{
      const page=block('pilot');
      const selector=h('input',{type:'range',id:'limit',min:0,max:config.self_service_cap_usd,step:10,value:run.threshold});
      const val=h('output',{for:'limit'}), outcome=block('whatif');
      outcome.setAttribute('aria-live','polite');
      const options=needs.map(([name,detail],i)=>{
        const check=h('input',{type:'checkbox',id:'need-'+i,onchange:refresh});
        return {check,label:h('label',{class:'choice',for:check.id},check,block('',b(name),h('span',null,detail)))};
      });
      const base='Replay approved historical tickets in read-only mode. Compare each recommendation with the decision made by a support lead.';
      const gate='Before enabling payments, require zero unauthorized refunds, a source for every policy answer and an auditable approval for every exception. Compare review time and cost with the current process.';
      const proposed=block('proposals');
      const status=block('sr');status.setAttribute('role','status');
      const jump=action('litebtn jump',()=>{proposed.parentElement.scrollIntoView({block:'start'});proposed.parentElement.focus({preventScroll:true});},'View pilot plan',icon('down',16));

      function refresh() {
        const limit=+selector.value;
        val.textContent=fmt(limit);
        selector.setAttribute('aria-valuetext',fmt(limit));
        // Reuse the browser policy engine without mutating the recorded case.
        const world={...WORLD,policy:{...WORLD.policy,refund:{...config,supervisor_approval_above_usd:limit}}};
        const email=world.orders[order.id].email;
        const test=amount=>E.evaluateRefund({role:'customer',order:order.id,email,requestEmail:email,amount},world).decision;
        const results=[full,small].map(amount=>{
          const decision=test(amount);
          return [fmt(amount)+' refund',({allow:'Within limit',require_approval:'Supervisor review',deny:'Blocked'})[decision.effect]];
        });
        outcome.replaceChildren(...results.map(([amount,d])=>block('spread',h('span',null,amount),b(d))));
        const selected=needs.filter((_,i)=>options[i].check.checked);
        status.textContent=selected.length+' requirements selected. Pilot plan updated.';
        const checks=selected.map(([key,,plan,verify,later])=>block('propose',
          h('h3',null,key),txt(plan),txt([b('How to test it'),verify],'validation'),txt([b('Consider later'),later],'defer')));
        proposed.replaceChildren(tag('Proposed pilot'),h('h2',null,'Start with a read-only trial'),txt(base),txt('For each eligible order, test automatic refunds totaling up to '+fmt(limit)+'. Route higher amounts to a supervisor.'),
          ...checks,...(!checks.length?[txt([b('What to consider later'),'Choose a condition to see when a new control would be worthwhile. For example, approvals that span shifts need a queue that survives a restart.'],'defer')]:[]),
          block('gatebox',b('When to expand'),txt(gate)),link('value','Estimate time and cost'));
        plan.limit=limit;
        plan.requirements=selected.map(s=>s[0]);
        plan.scope=['NORTHLIGHT  /  Proposed client pilot','Illustrative requirements only. No client system is connected.',
          'Approval limit: '+fmt(limit)+' per eligible order. Orders above '+fmt(config.self_service_cap_usd)+' go to a person.',
          ...results.map(pair=>pair.join(' — ')),'',base,
          ...selected.map(([name,,plan,verify,later])=>'\n'+name+'\n'+plan+'\nValidate — '+verify+'\nConsider later — '+later),
          '\nWhen to expand',gate].join('\n');
        plan.calculate();
      }
      const save=()=>plan.save();
      selector.oninput=refresh;
      const reset=()=>{selector.value=run.threshold;options.forEach(o=>{o.check.checked=false;});refresh();};
      page.append(headline('When would your team step in?','Try a limit on two sample requests. Your changes update the pilot brief. The recorded demo stays unchanged.',action('litebtn',reset,icon('back',16),'Reset')),
        block('fitgrid',
          block('paper choices',block('spread',h('label',{for:'limit'},'Automatic refund limit'),val),selector,
            outcome,txt('Both examples use order #'+order.id+'. Orders over '+fmt(config.self_service_cap_usd)+' go to a person regardless of this limit.','note'),
            h('h2',null,'Which conditions apply?'),options.map(o=>o.label),status,jump),
          block('paper plan',proposed,block('planbuttons',action('pilotbtn',save,icon('download'),'Save pilot brief'),link('rollout','See pilot plan')))));
      const saveButton=page.querySelector('.planbuttons button');
      const workload=txt('','note');
      outcome.after(workload);
      const warning=txt('Correct the business case inputs before saving.','note');
      proposed.parentElement.append(warning);
      plan.render=()=>{
        saveButton.disabled=!plan.value; warning.hidden=!!plan.value;
        workload.textContent=plan.value?plan.workload:'Update the business case assumptions.';
      };
      proposed.parentElement.tabIndex=-1;refresh();p.append(page);
    };
    // Separately labelled browser-only exercise for a Finance workshop.
    function financeLab() {
      const amount=h('select',{id:'invoice-total'},
        ...[10400,10100,10000].map(v=>h('option',{value:v},fmt(v))));
      const tolerance=h('select',{id:'tolerance'},
        ...[2,0,1,5].map(v=>h('option',{value:v},v+'%')));
      const receipt=h('input',{type:'checkbox',id:'received',checked:true});
      const output=block('finance-result');
      output.setAttribute('aria-live','polite');
      const update=()=>{
        const base=10000, delta=+amount.value-base, pct=100*delta/base;
        const match=receipt.checked && pct<=+tolerance.value;
        output.replaceChildren(tag('Recommendation only'),
          h('h3',null,!receipt.checked?'Hold for receiving':match?'Ready for AP review':'Send to the controller'),
          txt(!receipt.checked?'No receipt confirms delivery. Ask the receiving team to verify it before evaluating the variance.':
            'The invoice is '+fmt(delta)+' ('+pct+'%) above the order. That is '+(match?'within':'outside')+' the '+tolerance.value+'% tolerance.'),
          txt('No invoice was posted or paid.','note'));
      };
      for (const el of [amount,tolerance,receipt]) el.addEventListener('change',update);
      update();
      return h('details',{class:'paper finance-lab'},h('summary',null,'Try the same controls on a supplier invoice'),
        txt('Finance workshop · Synthetic data · Browser rules only. No ERP connection or AI call.'),
        h('h2',null,'Who reviews a mismatch on a $10,000 purchase order?'),
        block('finance-grid',block('',
          block('formgrid',block('field',h('label',{for:'invoice-total'},'Invoice amount'),amount),
          block('field',h('label',{for:'tolerance'},'Allowed variance'),tolerance)),
          h('label',{class:'receipt',for:'received'},receipt,' Delivery receipt on file')),output),
        txt('For a pilot, read the supplier invoice, purchase order and receipt with a restricted account. Retrieve the current matching policy. Send the evidence and reason to accounts payable (AP) for review. The existing finance workflow keeps approval authority.'),
        txt('Before a trial, confirm the matching rule, the exception owner and which activity counts toward platform usage. This exercise does not affect the refund pilot brief.','note'));
    }
    RENDER.design=p=>{
      const node=(sym,title,desc)=>block('flowunit',block('bubbleicon',icon(sym,20)),h('h3',null,title),txt(desc));
      const arrow=()=>block('flowarrow',icon('arrow',20));
      const group=(title,body,more)=>block('paper detailbox',h('h2',null,title),txt(body),more);
      p.append(block('pilot',headline('How the agent makes a decision','The model proposes an action. Python checks the user, order and policy before a tool can change the ledger.',link('case','Replay the case','litebtn')),
        block('paper blueprint',block('spread',tag('Runtime architecture'),h('small',null,'Recorded Python run')),
          block('flowchart',node('user','Customer request','Identify the requester and mask personal data.'),arrow(),
            node('flow','Orchestration','Route the request and validate each tool call.'),arrow(),
            block('twonodes',node('book','Policy search','BM25 retrieves cited paragraphs.'),node('box','Order service','Read delivery and balance.')),arrow(),
            node('shield','Rules in code','Check permissions, eligibility and limits.'),arrow(),
            block('twonodes',node('clock','Supervisor','Hold, decide and recheck.'),node('check','Test ledger','Record allowed refunds.'))),
          block('logstrip',icon('graph'),b('Across the workflow'),h('span',null,'Trace tool calls, log policy decisions and check the reply against the ledger.'))),
        financeLab(),
        block('detailsgrid',
          group('Which tools run?', 'Python calls the tools directly. A separate MCP adapter uses the same checks. The demo has one agent. There is no agent-to-agent exchange.',action('textact',()=>inspectRun(run.branches.pending),'See the recorded tool calls',icon('arrow',16))),
          group('Why keyword retrieval?', 'The sample has '+kb.chunks+' paragraphs across '+kb.documents+' policies. BM25 gives an inspectable baseline. Compare other methods if new questions return the wrong sources.', action('textact',benchmark,'Explore '+kb.total+' retrieval checks',icon('arrow',16))),
          group('What is simulated?', 'The browser replays scripted Python runs. Export mode saves refund postings in SQLite. Approvals stay in memory. A live model and durable approval queue need validation.',link('fit','Plan a client pilot'))),
        block('quickstats',link('build','Implementation guide'),link('rules','Test policy boundaries'),link('audit','Inspect the audit chain'))));
    };
    SHOW.design=sub=>{
      if(sub==='retrieval')benchmark();
      if(sub==='finance'){
        const lab=document.querySelector('.finance-lab');
        lab.open=true; lab.scrollIntoView({block:'start'});
      }
    };
  }
};

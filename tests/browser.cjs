'use strict';
// Optional end-to-end checks. Run with Node, Playwright and a Chromium installation.
const {chromium}=require('playwright');
const path=require('node:path'), {pathToFileURL}=require('node:url');
const fs=require('node:fs/promises'), assert=require('node:assert/strict');
const target=process.argv[2] || path.resolve(__dirname,'../site/index.html');
const uri=target.startsWith('https://')?target:pathToFileURL(path.resolve(target)).href;
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.BROWSER || undefined, args:['--disable-gpu']});
  try {
    for(const [width,height] of [[1280,720],[390,844],[320,700],[912,800]]){
      const page=await browser.newPage({viewport:{width,height},acceptDownloads:true});
      page.setDefaultTimeout(3500);
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      const get=s=>page.locator(s);
      const body=s=>get(s).innerText();
      const check=async (id)=>{
        await get('#p-'+id).waitFor({state:'visible'});
        const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
        assert.ok(overflow<=1,id+' overflows '+width+'px by '+overflow);
      };
      const visit=async id=>{await page.goto(uri+'#'+id);await check(id.split('-')[0]);};
      const checkReply=async pattern=>{
        const message=await body('.sam-reply .customer-copy');
        assert.match(message,pattern);
        assert.doesNotMatch(message,/\[[\w-]+#\d+\]|ledger|funds have moved/i);
        await get('.replylink').click();
        await get('dialog[open]').waitFor();
        const evidence=await get('#evidence').textContent();
        assert.equal(await get('#evidence .customer-copy').count(),0);
        assert.ok(!evidence.includes(message));
        assert.doesNotMatch(evidence,/Reply to (Sam|the customer)|No funds have moved/i);
        assert.match(evidence,/Tool calls in order/);
        assert.match(evidence,/Audit events/);
        await get('#evidence summary').first().click();
        assert.match(await body('#evidence details[open]'),/Damaged or wrong items/);
        await page.keyboard.press('Escape');
      };
      await visit('case');
      assert.equal(await body('.storytitle h2'),'How the agent decides');
      assert.match(await body('.decision'),/Awaiting approval/);
      await checkReply(/review your \$320 refund request.*haven’t issued/);
      await get('.story .sourcebtn').click();await get('dialog[open]').waitFor();
      await page.keyboard.press('Escape');
      await get('.confirm').click();assert.match(await body('.balance'),/\$320/);
      await checkReply(/approved.*issued your \$320 refund/);
      await get('.case-tools button').click();await get('.decline').click();
      assert.match(await body('.decision'),/Request declined/);assert.match(await body('.balance'),/\$0/);
      await checkReply(/declined your \$320 refund request.*follow up/);
      await get('#scenario-partial').click();assert.match(await body('.balance'),/\$200/);
      await checkReply(/issued the \$200 partial refund/);
      await get('.more-examples').click();
      assert.ok(await get('.other-examples:focus').count());
      const examples=['lost_package_escalates','forged_approval_id_rejected','false_refund_claim_blocked'];
      assert.equal(await get('.example-list a').count(),examples.length);
      for(const [i,id] of examples.entries()){
        await get('.example-list a').nth(i).click();await check('run');
        assert.equal(await get('#case-select').inputValue(),id);
        await visit('case');
      }
      await visit('run-policy-question-cited');
      const policyReply=await body('#p-run .k-answer .bubble');
      assert.match(policyReply,/30 days/);assert.doesNotMatch(policyReply,/returns_policy/);
      await visit('fit');await get('#need-0').check();
      await get('#limit').fill('150');
      assert.equal((await body('.whatif')).match(/Supervisor review/g).length,2);
      await visit('value');assert.match(await body('.business'),/480 supervisor reviews/);
      const net=await body('#bc-net');assert.match(net,/\$6,060\./);
      await get('#bc-assisted').fill('10');assert.match(await body('.business-out'),/No payback/);
      await get('#bc-adoption').fill('105');assert.match(await body('.business-out'),/Check your assumptions/);
      await get('#cost .pilot-head button').click();assert.equal(await body('#bc-net'),net);
      await get('.model-detail>summary').click();
      for (const el of await get('[id^="fc-mix-"]').all()) await el.fill('0');
      assert.match(await body('.business-out'),/at least one ticket/);
      await get('#cost .pilot-head button').click();await check('value');
      await visit('design-finance');
      await get('#invoice-total').selectOption('10100');assert.match(await body('.finance-result'),/Ready for AP/);
      await get('#received').uncheck();assert.match(await body('.finance-result'),/Hold for receiving/);
      await get('#received').check();await get('#tolerance').selectOption('0');
      assert.match(await body('.finance-result'),/controller/);
      await visit('rollout');
      const download=page.waitForEvent('download');await get('#p-rollout .pilotbtn').click();
      const content=await fs.readFile(await (await download).path(),'utf8');
      for(const phrase of ['Overnight approvals','$150','480 supervisor reviews','Delivery owner','Stop and recover',net]) assert.ok(content.includes(phrase),phrase);
      for(const extra of ['start','rules','team','audit','run','evals','build'])await visit(extra);
      await visit('rules');
      await get('#ans-ledger').fill('0');
      await get('#ans-text').fill("We've refunded you.");
      assert.match(await body('#p-rules'),/answer claims a refund but the ledger moved no money/);
      await get('#ans-text').fill('Your refund of $320 is waiting for approval.');
      assert.match(await body('#p-rules'),/This simulated reply passes the wording/);
      await visit('case');await get('#tour-start').click();
      for(const tab of ['fit','value','design','rollout']) {
        await page.getByRole('button',{name:'Next stop',exact:true}).click();
        await check(tab);
      }
      await page.getByRole('button',{name:'Finish',exact:true}).click();await check('case');
      assert.deepEqual(errors,[]);console.log(width+'px passed · decisions, evidence, discovery, economics, invoice, brief, extra pages, tour');
      await page.close();
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});

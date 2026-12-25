const {launch}=require('./driver.cjs'),assert=require('assert/strict');
launch(async(page,url)=>{
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const get=async()=>await(await fetch(url+'api/result')).json();
 const click=name=>page.locator('[data-do="'+name+'"]:visible').first().click();
 const go=id=>page.locator('.row[data-id="'+id+'"]').click();
 async function start(policy){
  await click('new');await click('example');await page.waitForSelector('#preview');
  await page.selectOption('#policy',policy);await click('start');
  await page.waitForFunction(()=>!document.querySelector('dialog').open,null,{timeout:30000});
  const state=await get();assert.equal(state.policy,policy);assert.equal(state.summary.passed,0);return state;
 }
 const waitDone=n=>page.waitForFunction(x=>document.querySelector('.tabs [data-k="done"] em').textContent===String(x),n);
 const base=await get();
 if(!base.plus){
  await click('describe');await page.getByText('AI 细看需要本机增强包').waitFor();await click('close');
  console.log('PASS base package fallback');
 }
 await click('keep');assert(await page.isDisabled('[data-do="confirmed"]'));await page.fill('#reason','实物与订单已复核');
 assert(!(await page.isDisabled('[data-do="confirmed"]')));await click('close');
 for(const policy of ['quick','standard']){
  const b=await start(policy);assert.equal(b.summary.sample,1);assert.equal(b.summary.blocked,true);
  await click('export');assert(await page.isDisabled('[data-do="save"]'));await click('close');await click('sample');
  assert.equal(await page.locator('.row').count(),1);
  if(policy==='quick'){
   await click('hold');await page.fill('#memo','抽检发现错款');await click('held');await waitDone(1);
   const after=await get();assert.equal(after.escalated,true);assert.equal(after.summary.passed,0);
   assert.equal(after.summary.pending,8);assert.equal(await page.locator('.row').count(),8);
  }else{
   await click('keep');await waitDone(1);const after=await get();
   assert.equal(after.summary.passed,5);assert.equal(after.summary.automatic,4);
   await click('export');assert(!(await page.isDisabled('[data-do="save"]')));await click('close')
  }
  console.log('PASS',policy)
 }
 await start('dual');await page.fill('#actor','初审甲');await go(4);await click('keep');await page.waitForSelector('.statuslink:has-text("待终审")');
 assert.equal((await get()).summary.second,1);
 await go(4);await click('final');await click('confirmed');await page.getByText('终审人必须与初审人不同。').waitFor();
 await click('close');assert.equal((await get()).summary.passed,0);
 await page.fill('#actor','终审乙');await click('final');await click('confirmed');await waitDone(1);
 const end=await get();assert.equal(end.summary.passed,1);assert.equal(end.log.length,2);assert.deepEqual(errors,[]);
 console.log('PASS dual, need distinct reviewers, override reason, audit history')
}).catch(e=>{console.error(e);process.exitCode=1});

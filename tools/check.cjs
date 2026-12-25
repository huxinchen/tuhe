const {launch,pause}=require('./driver.cjs'),assert=require('assert/strict'),fs=require('fs'),path=require('path');
const dir='.work/shots-v2';fs.mkdirSync(dir,{recursive:true});
launch(async(page,url)=>{
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const get=async()=>await(await fetch(url+'api/result')).json();
 const click=(name)=>page.locator('[data-do="'+name+'"]').first().click();
 const wait=sel=>page.waitForSelector(sel);
 const shot=async(name,sel='body')=>{
  await pause(280);
  await page.evaluate(async()=>await Promise.all([...document.images].filter(e=>e.loading!=='lazy'||e.complete).map(e=>e.decode().catch(()=>{}))));
  const loc=page.locator(sel).first();
  await loc.screenshot({path:dir+'/'+name+'.png',animations:'disabled'});
 };
 const lab=async()=>await page.locator('#details h3').textContent();
 const go=async id=>{await page.locator('.row[data-id="'+id+'"]').click();await pause(120)};
 const clicked=async(what,sel)=>{await click(what);await wait(sel)};
 const home=await get();
 assert.deepEqual(home.rows.slice(0,4).map(r=>r.issues[0]),['颜色不符','型号不符','缺图','重复图片']);
 assert.equal(home.summary.passed,0);
 assert.equal(home.rows.filter(r=>!r.issues.length).length,5);
 await shot('home');await shot('shoe','#details');
 await click('board');await wait('.brow');await shot('board');await click('close');
 await click('export');await wait('#out');assert(await page.isDisabled('[data-do=save]'));await click('report');await wait('[data-do=reveal]');
 const report=(await(await fetch(url+'api/status')).json()).export;
 assert(!fs.existsSync(path.join(report.folder,'已通过图片')));await click('close');
 if(home.plus&&process.env.CHECK_VL){
   await click('describe');await page.waitForFunction(()=>!document.querySelector('#opinion')?.textContent.includes('正在本机'),null,{timeout:200000});
   const observed=await page.locator('#opinion').textContent();console.log('VL',observed);assert(observed.includes('蓝')&&observed.includes('红'));
   await shot('vl','dialog');await click('close')
 }
 await click('new');await click('example');await wait('#preview');await shot('import','dialog');
 assert.equal(await page.locator('#preview>div').count(),5);
 assert.deepEqual(await page.locator('#preview>div:first-child span').allTextContents(),['SH-1024','轻量缓震运动鞋','红色','—','—','—']);
 await click('start');await page.waitForFunction(()=>!document.querySelector('dialog').open);await wait('.row');
 assert.notEqual(home.revision,(await get()).revision);
 await shot('queue','#queue');
 await page.fill('#search','PC-2016');assert.equal(await page.locator('.row').count(),1);
 await page.fill('#search','');await go(1);await shot('phone','#details');await shot('phoneFull');
 await click('evidence');await wait('dialog h2');await click('close');
 await go(2);await shot('missing','#details');await shot('missingFull');await go(3);await shot('dup','#details');await shot('dupFull');
 await go(0);await clicked('replace','#grid .option');assert.equal(await page.locator('#grid .option').count(),1);
 await click('toggle');await shot('replace','dialog');await click('use');await click('confirmed');await wait('.row[data-id="1"].selected');assert.equal(await lab(),'硅胶手机壳');
 await click('hold');await page.fill('#memo','请补发 iPhone 16 对应包装图');await click('held');await wait('.row[data-id="2"].selected');
 await click('hold');await page.fill('#memo','请补拍白色衬衫主图');await click('held');await wait('.row[data-id="3"].selected');
 await shot('dedup','#details');await click('keep');await wait('.row[data-id="4"].selected');
 await click('board');await click('bpass');await page.waitForFunction(()=>document.querySelectorAll('.bdo .primary').length===4);
 await click('close');
 for(const id of [5,6,7,8]){await go(id);await click('keep');await page.waitForFunction(x=>document.querySelector('[data-k="done"] em').textContent===String(x+1),id)}
 await wait('[data-k="done"].current');await pause(3900);
 await go(0);await shot('fixed','#details');await shot('fixedFull');
 await click('undo');await page.waitForFunction(()=>document.querySelector('[data-k="pending"] em').textContent==='1');await page.locator('.tabs [data-k="pending"]').click();
 assert.equal(await lab(),'轻量缓震运动鞋');await click('replace');await click('toggle');await click('use');await click('confirmed');await wait('[data-k="done"].current');
 await click('export');await wait('#out');await shot('save','dialog');await click('save');await wait('button[data-do="reveal"]');
 const state=await(await fetch(url+'api/status')).json();
 assert.equal(state.export.copied,7);assert.equal(state.export.pending,2);
 const destination=state.export.folder;
 await shot('complete','dialog');await click('close');
 assert.deepEqual(fs.readFileSync(path.join(destination,'已通过图片/SH-1024/SH-1024_01.png')),fs.readFileSync('demo/供应商来图/IMG_9236.png'));
 assert.deepEqual(fs.readdirSync(path.join(destination,'已通过图片/BG-4012')),['BG-4012_01.png']);
 assert(!fs.existsSync(path.join(destination,'已通过图片/PC-2016')));
 assert(!fs.existsSync(path.join(destination,'已通过图片/ST-3082')));
 assert.deepEqual(errors,[]);
 fs.writeFileSync('.work/result-v2.json',JSON.stringify(state.export));
 console.log('PASS',JSON.stringify(state.export));
},[],1340,794,2).catch(e=>{console.error(e);process.exitCode=1});

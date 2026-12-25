const {launch}=require('./driver.cjs'),fs=require('fs'),path=require('path'),assert=require('assert/strict');
(async()=>{
 const draft=path.resolve('.work','fixture'+Date.now());
 fs.mkdirSync(draft);
 const src=path.join(draft,'商品.csv');
 fs.writeFileSync(src,'\ufeff库存编码,Seller-SKU,Product Name,Color,Model\n甲,0051,轻量运动鞋,红色,\n乙,0052,双肩包,黑色,\n丙,0053,手机壳,,iPhone 16\n丁,0054,衬衫,白色,\n');
 for(const [to,im] of [['0051_01',1],['0052_01',3],['0053_01',4]])fs.copyFileSync('assets/item'+im+'.png',path.join(draft,to+'.png'));
 const args=['--table',src,'--images',draft];
 await launch(async(page,url)=>{
   const batch=await(await fetch(url+'api/result')).json();
   assert.equal(batch.demo,false);assert.equal(batch.rows[0].sku,'0051');
   assert.deepEqual(batch.rows.map(r=>r.issues),[['颜色不符'],[],['型号不符'],['缺图']]);
   assert.equal((await fetch(url+'api/demo',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).status,403);
   await page.fill('#actor','检验员甲');await page.click('button[data-do="hold"]');await page.fill('#memo','请提供红色商品图');await page.click('[data-do="held"]');
   await page.waitForSelector('button.selected[data-id="2"]');
 },args);
 await launch(async(page,url)=>{
   const batch=await(await fetch(url+'api/result')).json();
   assert.equal(batch.restored,1);assert.equal(batch.rows[0].memo,'请提供红色商品图');
   await page.fill('#actor','检验员甲');await page.click('[data-k="done"]');await page.click('[data-do="undo"]');
   await page.waitForSelector('.current[data-k="pending"]');
   console.log('PASS non-demo, distinct SKU, CSV, local review recovery, restricted post');
 },args);
})().catch(e=>{console.error(e);process.exitCode=1});

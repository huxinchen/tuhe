const fs=require('fs'),path=require('path'),{chromium}=require('playwright-core'),cp=require('child_process');
fs.mkdirSync('.work',{recursive:true});
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function launch(test,extra=[],width=1440,height=900,scale=1){
 const urlpath=path.resolve('.work',Math.random().toString(16).slice(2)+'.url');
 const exe=process.env.TESTEXE||process.env.TUHE_PYTHON||(process.platform==='win32'?'.venv/Scripts/python.exe':'.venv/bin/python');
 const proc=cp.spawn(exe,[...(process.env.TESTEXE?[]:['app.py']),'--headless','--out',path.resolve('.work/testOut'),'--url-file',urlpath,...extra],{windowsHide:true,env:{...process.env,PYTHONUTF8:1,LOCALAPPDATA:path.resolve('.work/user')}});
 let browser;
 proc.stderr.on('data',data=>process.stderr.write(data));proc.on('error',console.error);
 try{
 for(let i=0;i<300&&!fs.existsSync(urlpath);i++){if(proc.exitCode!==null)throw Error('Startup failed');await pause(100)}
 const url=fs.readFileSync(urlpath,'utf8');
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:scale,acceptDownloads:true});
 page.on('pageerror',console.error);
 page.on('console',msg=>{if(msg.type()==='error')console.log(msg.text())});
 page.setDefaultTimeout(8000);
 await page.goto(url);
 await page.waitForSelector('#details');
 await page.evaluate(()=>document.fonts.ready);
 await pause(350);
 await test(page,url);
 } finally {if(browser)await browser.close();proc.kill();if(fs.existsSync(urlpath))fs.unlinkSync(urlpath)}
}
module.exports={launch,pause};
if(require.main===module)launch(async(page)=>{
 for(const [width,height] of [[1440,900],[1280,720],[390,844]]){
 await page.setViewportSize({width,height});await pause(100);
 await page.screenshot({path:'.work/ui'+width+'.png',fullPage:true});
 }
}).catch(e=>{console.error(e);process.exitCode=1});

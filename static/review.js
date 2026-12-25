'use strict';
const policies={strict:'逐款全检',standard:'标准抽检 20%',quick:'快速抽检 5%',dual:'双人复核'};
const policyHints={strict:'每款都要人工确认后才能放行。',dual:'初审与终审须使用不同署名。',quick:'异常必审，正常款抽 5%，发现错图转全检。',standard:'异常必审，正常款抽 20%，发现错图转全检。'};
const needsReview=r=>['pending','first'].includes(statusOf(r));
const riskLabel=r=>({problem:'异常',uncertain:'存疑',normal:'未见异常'})[r.risk];
const inTab=(r,k)=>k==='all'||(k==='pending'?needsReview(r):k==='issues'?needsReview(r)&&r.issues.length:r.decision&&r.decision!=='first');
const matches=(r,k)=>!k||r.issues.includes(k)||k===riskLabel(r)||k==='抽检项'&&r.sampled||k===labels[statusOf(r)];
const priority=r=>r.decision==='first'?0:r.risk==='problem'?1:r.risk==='uncertain'?2:r.sampled?3:4;
const refUrl=(id,size='thumb')=>`reference/${batch.revision}/${id}/${size}`;
const context=()=>({revision:batch.revision,version:batch.version});
const actor=()=>$('#actor').value.trim();
const observations=new Map();
let boardActive=false,boardPage=0,boardFilter='all',boardScroll=0,approval=null;
function policyBar(){
 const s=batch.summary,percentage=s.required?Math.floor(100*s.reviewed/s.required):100;
 const note=batch.stale?'批次已失效，请重新导入':batch.escalated?'发现错图，已转全检':s.blocked?'还有 '+s.openSample+' 款待抽检':s.second?s.second+' 款待终审':'可放行 '+s.passed+' 款';
 return `<section class="statusbar"><span class="policy">${icon('ShieldCheck')} ${batch.policyName}</span>
 <div class="track"><i style="width:${percentage}%"></i></div><span>已复核 <b>${s.reviewed}</b> / ${s.required} 款</span>
 <div class="push"></div>
 <button class="riskcount" data-do="risk" data-k="异常"><i></i>异常 <b>${batch.rows.filter(r=>r.risk==='problem').length}</b></button>
 <button class="riskcount unsure" data-do="risk" data-k="存疑"><i></i>存疑 <b>${batch.rows.filter(r=>r.risk==='uncertain').length}</b></button>
 ${button(s.blocked?'sample':'export',note+icon('ChevronRight',14),s.blocked||batch.escalated?'statuslink warn':'statuslink')}</section>`;
}
function referenceButton(i){
 const p=batch.refs[i];
 return button('zoomref',p.bad?'无法读取':`<img src="${refUrl(i)}" alt="标准图" loading="lazy">`,'thumb',`data-id="${i}" title="${esc(p.path)}"`);
}
function decorateDetail(r,p,dup){
 const match=p&&r.comparisons[p.id];
 if(match&&!dup&&!p.bad){
  const box=$('#photo');
  box.classList.add('sideBySide');
  box.innerHTML=`<button class="side" data-do="zoomref" data-id="${match.ref}"><small>标准图</small><img src="${refUrl(match.ref,'view')}" alt="标准图">${txt(batch.refs[match.ref].path)}</button>
  <button class="side" data-do="zoom" data-id="${p.id}"><small>${r.selected.includes(p.id)&&r.decision?'已选图片':'供应商来图'}</small><img src="${picUrl(p.id,'view')}" alt="供应商来图">${txt(p.path)}</button>
  <span class="score" title="DINOv2 余弦相似度，仅反映外观接近程度">${icon('ScanEye',15)} 外观相似度 ${match.score.toFixed(2)}</span>`;
 }
 if(r.decision==='first')$('.why .truncate').textContent='初审人 '+r.firstActor+'　请换人终审，核对全部选图。';
 if(r.need&&r.need>0)$('.dhead>span').textContent='第 '+r.line+' 行 · 需 '+r.need+' 张';
 if(!r.decision&&!r.issues.length){
  const btn=$('[data-do="keep"]');
  if(btn){btn.className='primary';btn.textContent=batch.policy==='dual'?'初审通过':r.sampled?'抽检通过':'确认通过';$('.actions').append(btn);$('[data-do="replace"]').className='outline'}
 }
}
function requireActor(){
 if(actor())return true;
 if(m.open)m.close();
 boardActive=false;
 $('#actor').focus();toast('请先在右上角填写复核人姓名或工号');return false;
}
function history(){
 const r=batch.rows[focusId],ev=batch.log.filter(e=>e.id===r.id).reverse();
 pop('审核记录',`<h3>${esc(r.name||r.sku)}</h3>${ev.map(e=>`<section class="note"><b>${esc(e.actor)}　${({keep:'确认采用',hold:'待补换',first:'初审通过',final:'终审通过','':'撤销处理'})[e.step]}</b>　${esc(e.when)}<br>${esc(e.selected.map(i=>pFor(i).path).join('、'))}<br>${esc(e.memo)}${e.expanded?'　已转全检':''}</section>`).join('')||'<p>还没有人工操作。</p>'}`,button('close','返回','primary'));
}
async function decide(action,ids=[],memo=''){
 if(!requireActor())return;
 const r=batch.rows[focusId],loc=visible.indexOf(r),next=visible[loc+1]||visible[loc-1];
 const sent={...context(),id:r.id,action,selected:ids,memo,actor:actor()};
 const res=await api('review',sent);
 if(res.event.expanded)batch=await api('result');
 else{
  batch.rows[r.id]=res.row;batch.summary=res.summary;batch.version=res.version;batch.log.push(res.event);
 }
 if(!batch.demo)sessionStorage.setItem('reviewer',sent.actor);
 if(['pending','issues'].includes(filter)&&next&&action)focusId=next.id;
 if(!batch.rows.some(row=>inTab(row,filter))){filter=batch.rows.some(needsReview)?'pending':'done';issue=query=''}
 if(issue&&!batch.rows.some(row=>inTab(row,filter)&&matches(row,issue)))issue='';
 m.close();imgIndex=0;render();
 if(boardActive){board(false);return}
 toast(res.event.expanded?'发现漏检，全批已转为逐款复核':({first:'已初审，请另一位同事终审',keep:'已确认采用',final:'终审完成',hold:'已标记待补换','':'已撤销处理'})[res.event.step])
}
async function verifySelection(ids,action='keep',origin='current'){
 if(!requireActor())return;
 const r=batch.rows[focusId];
 if(r.need>ids.length){toast('图片不足，请选齐 '+r.need+' 张或退回补换');if(m.open)error('图片不足，请选齐 '+r.need+' 张或退回补换。');return}
 const ctx=context(),reviewer=actor();
 const data=await api('verify',{...ctx,id:r.id,action,selected:ids});
 if(focusId!==r.id||reviewer!==actor()||ctx.revision!==batch.revision||ctx.version!==batch.version)return;
 Object.entries(data.ocr).forEach(([i,t])=>pFor(+i).ocr=t);r.comparisons=data.comparisons;
 const memo=origin==='gallery'?'人工重新选图':origin==='dedup'?'相同文件仅保留一张':'已看图核对';
 const warnings=data.warnings;
 if(action==='keep'&&!warnings.length&&ids.length===1&&(origin==='dedup'||origin==='board'||!r.issues.length&&origin==='current'))return decide(action,ids,memo);
 approval={rid:r.id,ids,action,memo,required:warnings.length>0&&action!=='final'};
 const hint=approval.required?'冲突仍在，请写明采用依据（必填）':'复核备注（选填）';
 pop(action==='final'?'终审确认':origin==='gallery'?'核对所选图片':'确认使用原图',`<h3>${esc(r.sku)}　${esc(r.name)}</h3>
 <p>表格要求　${esc([r.color,r.model,r.need?r.need+' 张':''].filter(Boolean).join(' / ')||'核对品类和款式')}　 本次采用 ${ids.length} 张</p>
 ${r.firstActor?`<p>初审人　${esc(r.firstActor)}　${esc(r.memo)}</p>`:''}
 <div class="verified">${ids.map(i=>{const p=pFor(i);return `<div>${img(p)}${txt(p.path)}<small>${esc([p.category,p.color?p.color+'色':'',p.ocr,r.comparisons[i]?'相似度 '+r.comparisons[i].score.toFixed(2):''].filter(Boolean).join(' / '))}</small></div>`}).join('')}</div>
 ${warnings.map(s=>`<div class="note warnnote">${esc(s)}</div>`).join('')}
 <label>${hint}<textarea maxlength="300" id="reason" rows="2"></textarea></label>`,
 button('close','取消','outline')+button('confirmed',action==='final'?'终审通过':batch.policy==='dual'?'提交初审':'确认采用','primary',approval.required?'disabled':''),'large')
}
function confirmKeep(){
 const r=batch.rows[focusId],set=new Set();
 const ids=r.photos.filter(i=>{const p=pFor(i);if(p.bad||set.has(p.digest))return false;set.add(p.digest);return true});
 return verifySelection(ids,'keep',r.issues.length===1&&r.issues[0]==='重复图片'?'dedup':'current');
}
function chooseExport(){
 const s=batch.summary,can=s.passed>0&&!s.blocked&&!batch.stale;
 const hint=batch.stale?'文件有变化，请重新导入。':s.blocked?'抽检还差 '+s.openSample+' 款，暂不允许导出图片。':can?'将复制 '+s.copied+' 张图片，另有 '+(s.total-s.passed)+' 款未放行。':'暂无可放行图片。可以先导出报告，继续复核。';
 pop('验收与导出',`<div class="success">${icon('ShieldCheck',32)}<div><h3>${batch.policyName}　可放行 ${s.passed} / ${s.total} 款</h3><p>${hint}</p></div></div>
 <div class="statgrid">${[['人工确认',s.manual],['待复核',s.pending],['待终审',s.second],['待补换',s.hold]].map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('')}</div>
 ${s.sample?`<div class="note">${batch.escalated?'抽检发现问题，本批已转全检。':'初检未见异常的商品中抽查 '+s.sample+' 款。另有 '+s.automatic+' 款随抽检结果放行。'}</div>`:''}
 <p>导出前重新核验商品表、来图和标准图。报告包含审核记录和图片去向，原文件保持不变。</p>
 <label class="stack">副本命名方式<select id="mode"><option value="sku">按商品编码和序号命名</option><option value="original">保留原文件名，同名加序号</option></select></label>
 <div class="stack">保存位置<div class="note line"><span id="out">${esc(lastOut)}</span>${button('dest','更改','link')}</div></div>`,button('report','只导出报告','outline',batch.stale?'disabled':'')+button('save',icon('Download',17)+' 导出已放行图片','primary',can?'':'disabled'));
}
async function sendExport(onlyReport){
 await api('export',{...context(),mode:$('#mode').value,onlyReport});
 try{await waitJob('export')}catch(e){batch=await api('result');render();throw e}
}
function board(reset=true){
 if(reset){boardPage=0;boardFilter='all';boardScroll=0}
 const list=batch.rows.filter(r=>inTab(r,boardFilter)),pages=Math.max(1,Math.ceil(list.length/24));
 boardPage=Math.max(0,Math.min(pages-1,boardPage));boardActive=true;
 pop('整批看图',`<div class="btools">${['all','pending','issues'].map(k=>button('bfilter',labels[k],boardFilter===k?'active':'',`data-k="${k}"`)).join('')}<span class="push"></span><small>点击图片放大，点击商品进入复核</small></div>
 <div class="bgrid">${list.slice(boardPage*24,boardPage*24+24).map(r=>{
 const quick=needsReview(r)&&!r.issues.length&&r.photos.length===1&&!r.decision;
 return `<article class="brow"><div class="binfo">${button('bopen',txt(r.name||r.sku),'blink',`data-id="${r.id}"`)}${txt([r.sku,r.color,r.model].filter(Boolean).join(' / '))}${badge(r)}</div>
 <div class="bimages">${r.refs.slice(0,1).map(i=>button('bzoom',`<img loading="lazy" src="${refUrl(i)}" alt="标准图"><small>标准</small>`,'bthumb ref',`data-id="${i}" data-ref="1"`)).join('')}
 ${pick(r).map(i=>button('bzoom',img(pFor(i))+txt(pFor(i).path),'bthumb',`data-id="${i}" title="${esc(pFor(i).path)}" ${pFor(i).bad?'disabled':''}`)).join('')||'<small>没有来图</small>'}</div>
 <div class="bdo">${button('bopen',needsReview(r)?'去复核':'查看','outline',`data-id="${r.id}"`)}${quick?button('bpass',batch.policy==='dual'?'初审':'通过','primary',`data-id="${r.id}"`):''}</div></article>`}).join('')||'<p>该分组没有商品。</p>'}</div>`,
 `<small>共 ${list.length} 款</small><span class="push"></span>`+button('bprev','上一页','bare',boardPage?'':'disabled')+`${boardPage+1} / ${pages}`+button('bnext','下一页','bare',boardPage<pages-1?'':'disabled')+button('close','完成','outline'),'board');
 m.scrollTop=boardScroll;
}
async function describe(){
 const r=batch.rows[focusId],id=pick(r)[imgIndex],p=pFor(id),ref=r.comparisons[id]?.ref;
 if(!batch.plus){pop('AI 细看需要本机增强包','<p>将增强包解压到软件目录，使 vision-plus 文件夹与 Tuhe.exe 并列，重启后即可使用。常规核对、标准图比对及人工审核均可独立使用。</p>',button('close','知道了','primary'));return}
 const key=[batch.revision,r.id,id,ref].join('-');
 pop('AI 细看',`<div class="aiPreview">${img(p,'view')}${ref!=null?`<img src="${refUrl(ref,'view')}" alt="标准图">`:''}</div>
 <small>图一为当前来图${ref!=null?'，图二为标准图':''}</small><div class="note" id="opinion">正在本机载入 Qwen3-VL 并分析图片，请稍候…</div>
 <p>这是模型对画面的描述，可能认错。核实商品和包装后，请自行决定是否放行。</p>`,button('close','返回复核','primary'));
 const target=$('#opinion');
 try{if(!observations.has(key))observations.set(key,(await api('describe',{...context(),id:r.id,photo:id})).observation);
 target.textContent=observations.get(key)}catch(e){target.textContent=e.message}
}

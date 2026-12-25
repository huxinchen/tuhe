'use strict';
const $=(s,root=document)=>root.querySelector(s), $$=(s,root=document)=>Array.from(root.querySelectorAll(s));
const m=$('#modal'),main=$('#main');
const icon=(name,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name]||''}</svg>`;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const button=(action,html,cls='',attr='')=>`<button type="button" class="${cls}" data-do="${action}" ${attr}>${html}</button>`;
const pretty=n=>n.toLocaleString('zh-CN');
const statusOf=r=>r.decision||(r.required?'pending':'clear');
const labels={pending:'待复核',clear:'抽检免审',first:'待终审',keep:'已确认',hold:'待补换',all:'全部商品',done:'已处理',issues:'异常与存疑'};
const hues={'红':'#f14645','蓝':'#2159e9','黑':'#20222b','白':'#fff','橙':'#f28028','黄':'#ffce16','绿':'#279369','粉':'#f092ba','紫':'#b194de','棕':'#a26337','灰':'#999'};
const txt=(str)=>`<span class="truncate" title="${esc(str)}">${esc(str)}</span>`;
const swatch=s=>s&&hues[s[0]]?`<span class="swatch" style="background:${hues[s[0]]}"></span>`:'';
const sleep=ms=>new Promise(done=>setTimeout(done,ms));
let batch,filter='pending',query='',issue='',focusId=0,imgIndex=0,visible=[],page=0,toastTimer,lastOut='',inFlight=false;
let form={},options={},checked=new Set(),galleryMode='free',galleryText='',limit=60,expanded=false;
const stateMap={keep:'green',hold:'amber',clear:'slate',pending:'red',first:'violet'};
const pFor=id=>batch.pics[id];
const pick=r=>['keep','first'].includes(r.decision)?r.selected:r.focus!=null?[r.focus,...r.photos.filter(id=>id!==r.focus)]:r.photos;
const unused=()=>{const used=new Set(batch.rows.flatMap(r=>r.selected));return batch.pics.filter(p=>!p.owners.length&&!used.has(p.id))};
const picUrl=(id,sz='thumb')=>`picture/${batch.revision}/${id}/${sz}`;
const img=(p,sz='thumb')=>p&&!p.bad?`<img alt="商品图" src="${picUrl(p.id,sz)}" ${sz==='thumb'?'loading="lazy"':''}>`:icon('ImageOff',26);
const flag=r=>r.issues[0]||(r.sampled?'抽检项':r.required?'待确认':batch.summary.blocked?'等待抽检':'抽检通过');
function toast(text){const el=$('#toast');el.textContent=text;el.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('show'),3700)}
async function api(cmd,body){
 const res=await fetch('api/'+cmd,body?{method:'POST',headers:{'Content-Type':'application/json','X-Tuhe':'1'},body:JSON.stringify(body)}:{});
 if(!res.headers.get('content-type')?.includes('application/json'))throw Error('图核已关闭或页面已失效，请重新启动。');
 const data=await res.json();if(!res.ok)throw Error(data.error);return data;
}
function show(html,cls=''){
 m.className=cls;m.innerHTML=html;if(!m.open)m.showModal();m.scrollTop=0;
}
function pop(title,body,footer='',cls=''){
 show(`<div class="mhead"><h2>${title}</h2>${button('close',icon('X',20),'bare small','aria-label="关闭"')}</div><div class="mbody">${body}</div>${footer?`<div class="mfoot">${footer}</div>`:''}`,cls)
}
function error(e){if(!batch&&!main.textContent.trim())main.innerHTML='<div class="fallback">请选择一份商品表和一个图片文件夹开始。</div>';pop('操作未完成',`<p>${esc(e.message||e)}</p>`,button('close','知道了','primary'))}
function explain(r){
 const p=pFor(pick(r)[0]),v=flag(r);
 if(r.decision)return txt(r.memo||(r.decision==='hold'?'不导出副本':'已选 '+r.selected.length+' 张'));
 if(v.startsWith('颜色'))return `${esc(r.color)} ${icon('ArrowRight',14)} ${p?.color?p.color+'色':'待核实'}`;
 if(v.startsWith('型号'))return `${esc(r.model)} ${icon('ArrowRight',14)} ${esc(p?.ocr||'待核实')}`;
 if(v==='重复图片')return r.photos.length+' 张来图';
 if(v==='缺图')return '未找到图片';
 return esc([r.color,r.model].filter(Boolean).join(' / ')||r.photos.length+' 张来图');
}
function badge(r){
 const s=statusOf(r),v=r.decision?labels[s]:flag(r);
 const kind=s==='pending'?(r.sampled?'violet':r.risk==='normal'?'slate':r.risk==='uncertain'?'amber':'red'):stateMap[s];
 return `<span class="badge ${kind}">${s==='keep'?icon('CircleCheck',14):''}${esc(v)}${!r.decision&&r.issues.length>1?' +'+(r.issues.length-1):''}</span>`
}
function render(){
 const rows=batch.rows,s=batch.summary,counts={all:rows.length,pending:s.pending+s.second,issues:rows.filter(r=>r.issues.length&&needsReview(r)).length,done:s.done};
 const free=unused();
 main.innerHTML=`<div id="intro"><div class="titling"><div class="line"><h1>${esc(batch.table.replace(/\.[^.]+$/,''))}</h1>${batch.demo?'<span class="sample">演示数据</span>':''}</div>
 <div class="meta">${icon('FileSpreadsheet',16)} ${txt(batch.sheet)}<i></i>${pretty(rows.length)} 款商品<i></i>${icon('Images',16)} ${pretty(batch.pics.length)} 张图片</div></div>
 <div class="group">${button('board',icon('LayoutGrid')+' 整批看图','outline','id="board"') }
 ${button('gallery',icon('Images')+' 图片库'+(free.length?`<span class="bubble">${free.length} 未匹配</span>`:''),'outline','id="library"') }
 ${button('export',icon('Download')+' 验收与导出','dark','id="export"')}</div></div>
 ${policyBar()}
 <div class="workspace"><section id="queue" class="panel">
 <div class="tabs">${['pending','issues','done','all'].map(k=>button('filter',labels[k]+`<em>${counts[k]}</em>`,filter===k?'current':'',`data-k="${k}"`)).join('')}</div>
 <div class="tools"><label class="search">${icon('Search',17)}<input id="search" type="search" placeholder="搜索商品、编码或文件名" value="${esc(query)}"></label>
 <label class="filterbox">${icon('ListFilter',16)}<select id="issues" aria-label="筛选问题"><option value="">全部类型</option>${Array.from(new Set(['异常','存疑','未见异常','抽检项','待终审','待补换',...rows.flatMap(r=>r.issues)])).map(v=>`<option ${v===issue?'selected':''}>${esc(v)}</option>`).join('')}</select></label></div>
 <div class="thead"><span>商品 / 编码</span><span>核对结果</span><span>状态</span></div><div id="list"></div><div class="paginator" id="pagination"></div></section>
 <section id="details" class="panel"></section></div>`;
 refreshList();
}
function refreshList(){
 const q=query.trim().toLowerCase();
 visible=batch.rows.filter(r=>inTab(r,filter)&&matches(r,issue)&&(!q||[r.name,r.sku,r.model,r.color,...r.photos.map(i=>pFor(i).path)].join(' ').toLowerCase().includes(q)));
 if(filter==='pending')visible.sort((a,b)=>priority(a)-priority(b));
 let i=visible.findIndex(r=>r.id===focusId);
 if(i<0){focusId=visible[0]?.id??-1;i=0;imgIndex=0;expanded=false}
 page=Math.floor(i/50);
 $('#list').innerHTML=visible.slice(page*50,page*50+50).map(r=>
 `<button class="row ${r.id===focusId?'selected':''}" data-do="row" data-id="${r.id}">
 <span class="prod"><span class="thumb">${img(pFor(pick(r)[0]))}</span><span class="desc">${txt(r.name||r.sku||'未命名商品')}<small>${esc(r.sku||'缺编码')}</small></span></span>
 <span class="reason">${explain(r)}</span><span class="rowstate">${badge(r)}${icon('ChevronRight',16)}</span></button>`).join('')||
 `<div class="empty">${icon('CheckCheck',32)}<strong>${q||issue?'没有符合条件的商品':filter==='pending'?'当前没有待复核商品':'暂无商品'}</strong>${button('all','查看全部商品','link')}</div>`;
 $('#pagination').innerHTML=`<span>共 ${pretty(visible.length)} 款</span><span class="push"></span>${visible.length>50?button('pagePrev',icon('ChevronLeft',16),'bare small',page?'':'disabled')+(page+1)+' / '+Math.ceil(visible.length/50)+button('pageNext',icon('ChevronRight',16),'bare small',(page+1)*50>=visible.length?'disabled':''):`<span class="keyboard">使用 <kbd>↑</kbd> <kbd>↓</kbd> 切换商品</span>`}`;
 const picked=$('#list .selected'),list=$('#list');
 if(picked){const a=picked.getBoundingClientRect(),b=list.getBoundingClientRect();if(a.top<b.top)list.scrollTop-=b.top-a.top;if(a.bottom>b.bottom)list.scrollTop+=a.bottom-b.bottom}
 detail();
}
function change(id){
 if(id===undefined)return;
 expanded=false;focusId=id;imgIndex=0;refreshList();
 if(innerWidth<=860)$('#details').scrollIntoView({behavior:'smooth'});
}
function step(by){change(visible[visible.findIndex(r=>r.id===focusId)+by]?.id)}
function detail(){
 const r=batch.rows[focusId],el=$('#details');
 if(!r){el.innerHTML=`<div class="empty">${icon('FileCheck2',40)}<strong>选择商品查看核对详情</strong>${button('export','导出当前结果','outline')}</div>`;return}
 const ids=pick(r),p=pFor(ids[imgIndex]),idx=visible.indexOf(r),v=flag(r),dup=v==='重复图片'&&!r.decision&&ids.length===2,hasModel=!!r.model&&!v.startsWith('颜色');
 const isColor=!hasModel&&!!r.color;
 let ex=hasModel?r.model:r.color||r.name||r.sku;
 let got=hasModel?(p?.ocr||'未读到型号'):isColor?(p?.color?p.color+'色':'待核实'):(p?.category||'—');
 let label=hasModel?'图片文字':isColor?'图片主色':'AI 品类候选';
 if(!p||p.bad){got=p?'无法读取':'未找到图片';label='图片目录'}
 if(dup){ex='2 张来图';got='1 张有效副本';label='去重后'}
 const similar=hasModel?ex.replace(/\s/g,'').toLowerCase()===got.replace(/\s/g,'').toLowerCase():isColor?ex.includes(p?.color||'无'):false;
 const desc=r.decision?(r.memo||labels[r.decision]):r.notes[0]||'本次已检查'+r.checked.join('、')+'。';
 const group=`<div class="arrows">${button('prev',icon('ChevronLeft',17),'bare small',idx===0?'disabled aria-label="上一款"':'aria-label="上一款"')}<small>${idx+1} / ${visible.length}</small>${button('next',icon('ChevronRight',17),'bare small',idx+1===visible.length?'disabled aria-label="下一款"':'aria-label="下一款"')}</div>`;
 const tile=(photo)=>`<button class="view" data-do="zoom" data-id="${photo?.id}" ${!photo||photo.bad?'disabled':''}>${img(photo,'view')}${dup?txt(photo.path):''}</button>`;
 const canKeep=r.sku&&r.photos.some(i=>!pFor(i).bad);
 const end=r.decision==='first'?button('undo','撤销初审','outline')+button('hold','退回补换','outline')+button('final','终审通过','primary'):
 r.decision?button('undo',icon('RotateCcw',16)+' 撤销处理','outline')+button('history',icon('ListChecks',16)+' 审核记录','primary'):
  button('hold',icon('Flag',16)+' 待补换','outline')+(!dup&&canKeep?button('keep','确认原图','outline'):'')+
  (dup?button('keep',icon('Copy',16)+' 只保留一张','primary'):button('replace',icon('ArrowRightLeft',16)+(p?' 更换图片':' 选择补图')+(r.suggestions.length?' · '+r.suggestions.length+' 候选':''),'primary',r.sku?'':'disabled'));
 el.innerHTML=`<div class="dhead"><h2>复核详情</h2><span>源表第 ${r.line} 行</span>${p&&!p.bad?button('describe',icon('Sparkles',15)+' AI 细看','smart'):''}<div class="push"></div>${group}</div>
 <div class="viewer ${dup?'duo':''}" id="photo">
 ${p&&!p.bad?(dup?ids.map(i=>tile(pFor(i))).join(''):tile(p)):`<div class="empty">${icon('ImageOff',45)}<strong>${p?'无法读取图片':'未找到商品图'}</strong><span>${esc(p?.path||r.sku)}</span></div>`}
 ${p&&!p.bad&&!dup?`<div class="candidate">${icon('ScanEye',16)} ${esc(p.category||'图片预览')}</div>${button('zoom',icon('Maximize2',16),'zoom',`data-id="${p.id}" aria-label="放大"`)}
 <div class="legend">${txt(p.path)}<span>${p.size}</span></div>`:''}</div>
 ${ids.length>1&&!dup?`<div class="strip">${ids.map((i,n)=>button('thumb',img(pFor(i)),'thumb '+(n===imgIndex?'on':''),`data-n="${n}"`)).join('')}</div>`:''}
 <div class="readout"><div class="line"><h3>${esc(r.name||r.sku||'未命名商品')}</h3>${badge(r)}</div>
 <div class="comparison"><div><small>${dup?'供应商图片':'商品表'}</small><strong>${isColor&&!dup?swatch(ex):''}${txt(ex)}</strong></div>
 <div class="compareicon">${icon('ArrowRight',20)}</div>
 <div><small>${label}</small><strong>${isColor&&p&&!dup?swatch(got):''}${txt(got)}</strong></div></div>
 <button class="why" data-do="evidence" title="${esc(desc)}">${icon('Info',15)}${txt(desc)}${icon('ChevronDown',15)}</button></div>
 <div class="actions">${end}</div>`;
 decorateDetail(r,p,dup);
}
function evidence(){
 const r=batch.rows[focusId];
 pop('核对依据',`<h3>${esc(r.name)}　${esc(r.sku)}</h3><p>源表第 ${r.line} 行　${esc(r.match||'未关联')}　${esc(r.checked.join('、'))}</p>
 ${r.notes.map(note=>`<div class="note">${esc(note)}</div>`).join('')}
 ${[...new Set([...r.photos,...r.selected])].map(i=>{const p=pFor(i);return `<div class="item"><div class="thumb">${img(p)}</div><div><b>${esc(p.path)}</b><p>${esc([p.size,p.category?'AI 候选 '+p.category:'',p.color?'主色 '+p.color+'色':'',p.ocr?'图中文字 '+p.ocr:'',p.dup?'同图 '+p.dup:'',p.bad].filter(Boolean).join('　'))}</p></div></div>`}).join('')}
 ${r.refs.length?`<h3>标准图库</h3><div class="refset">${r.refs.map(i=>referenceButton(i)).join('')}</div>`:''}
 <p>品类只核对能从商品名识别的常见类别。型号依据可读文字核对。外观相似度无法证明同款。换图后保留原始检查记录。</p>`,button('history','审核记录','outline')+button('close','返回','primary'))
}

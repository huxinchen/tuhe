// The desktop server uses a fresh loopback port each launch. Only a non-identifying
// preference is stored locally. No repository request is sent until a link is opened.
let starSeen=false;
function rememberStar(){
 starSeen=true;
 try {document.cookie='tuhe_star_seen=1; Max-Age=34560000; Path=/; SameSite=Strict';}catch{}
}
document.querySelector('.repo-star').addEventListener('click',rememberStar);
function afterExport(){
 if(starSeen)return;
 try {if(document.cookie.split('; ').includes('tuhe_star_seen=1'))return;}catch{}
 const row=document.createElement('aside');
 row.className='tuhe-invite';
 row.innerHTML='<strong>图核帮到你了吗？ · Was Tuhe helpful?</strong><div><a href="https://github.com/huxinchen/tuhe" target="_blank" rel="noopener noreferrer">去 GitHub 点 Star · Star on GitHub</a><button type="button">已点过 / 关闭 · Dismiss</button></div>';
 row.querySelector('button').onclick=()=>row.remove();
 row.querySelector('a').onclick=()=>setTimeout(()=>row.remove(),0);
 m.querySelector('.mbody').append(row);
 rememberStar();
}
function newCheck(){
 const t=form.t,f=form.f;
 const fields={sku:'商品编码',name:'商品名称',color:'颜色',model:'适用型号',file:'指定图片',qty:'应有图数'};
 const opt=(list,n)=>list.map((v,i)=>`<option value="${i}" ${i===n?'selected':''}>${esc(v)}</option>`).join('');
 const mapping=t?`<div class="sheetline"><label>工作表 <select id="sheet">${opt(t.sheets,t.sheet)}</select></label><label>表头行 <input id="header" type="number" min="1" value="${t.header}"></label>${button('update','刷新预览','link')}<span class="push"></span>共 ${pretty(t.count)} 行</div>
 <div class="mapping">${Object.entries(fields).map(([k,n])=>`<label>${n}<select data-col="${k}"><option value="-1">不使用</option>${opt(t.headers,t.mapping[k])}</select></label>`).join('')}</div>
 <div id="preview"></div><small id="nameKey"></small>`:
 `<div class="note">首行放列名，每行一款商品。编码请设为文本。支持 Excel、CSV 和 TSV，可在导入后选择工作表和表头行。</div>`;
 pop('新建核对',`<div class="line subtitle">选择本机文件<span class="push"></span><a href="demo.xlsx" download>${icon('Download',15)} 下载示例表</a></div>
 <div class="inputs">${button('picktable',icon('FileSpreadsheet',25)+`<span>${txt(t?.name||'选择商品表')}<small>Excel / CSV / TSV</small></span>`,'filePick '+(t?'chosen':''))}
 ${button('pickfolder',icon('FolderOpen',25)+`<span>${txt(f?.name||'选择图片文件夹')}<small>${f?pretty(f.count)+' 张图片':'包含子目录'}</small></span>`,'filePick '+(f?'chosen':''))}</div>
 ${mapping}
 <div class="reviewConfig"><label>审核方式<select id="policy">${Object.entries(policies).map(([k,v])=>`<option value="${k}" ${k===(form.policy||'strict')?'selected':''}>${v}</option>`).join('')}</select></label>
 <label>标准图库（可选）<div class="refpick">${button('pickref',icon('FolderSearch',16)+txt(form.ref?form.ref.name+' · '+form.ref.count+' 张':'选择独立标准图文件夹'),'outline') }${form.ref?button('noref',icon('X',17),'bare small','aria-label="移除标准图库"'):''}</div></label></div>
 <div id="policyHint">${policyHints[form.policy||'strict']} 标准图按编码命名，可放入同编码子目录。</div>
 <div class="checkline"><label><input type="checkbox" id="useAI" ${form.ai?'checked':''}> AI 品类核对</label><small>本机识别常见商品。主色和型号文字按表中信息检查。</small></div>
 <details><summary>图片如何与商品关联？</summary><p>优先使用指定文件名或相对路径，多张用分号隔开。未指定时，支持以完整编码命名的目录或以编码开头的图片，例如 SH-1024_01.png。无法关联的图片会列入图片库。</p>
 ${f?`<p>目录示例　${esc(f.examples.join('、'))}</p>`:''}</details>
 <div class="error" id="formError"></div>`,
 button('example',icon('RefreshCw',15)+' 填入示例','bare')+'<span class="push"></span>'+button('close','取消','outline')+button('start','开始核对 '+icon('ArrowRight',16),'primary',t&&f?'':'disabled'),'large');
 if(t)preview();
}
function preview(){
 const t=form.t;
 if(!t)return;
 $('#nameKey').textContent=t.mapping.sku<0?'未选编码列。将以商品名称作为编码配图和命名，重名商品请人工确认。':'';
 $('#preview').innerHTML=t.preview.map(([n,row])=>`<div>${['sku','name','color','model','file','qty'].map(k=>txt(row[t.mapping[k]]||'—')).join('')}</div>`).join('')||'当前工作表没有数据行。';
}
async function loadPart(k){
 const t=form.t;
 const data=k==='preview'?{sheet:Number($('#sheet').value),header:Number($('#header').value)||0}:{};
 $('#formError').textContent='';m.classList.add('busy');
 try{
  const result=await api(k,data);if(result.cancelled)return;
  if(k==='standard')form.ref=result;
  else if(k==='folder')form.f=result;
  else {
    form.t=result;
  }
  newCheck()
 }catch(e){$('#formError').textContent=e.message}finally{m.classList.remove('busy')}
}
async function startScan(){
 if(Number($('#header').value)!==form.t.header||Number($('#sheet').value)!==form.t.sheet){await loadPart('preview');return}
 try{await api('scan',{mapping:form.t.mapping,ai:form.ai,policy:form.policy||'strict',standard:!!form.ref})}
 catch(e){$('#formError').textContent=e.message;return}
 form={ai:true};
 await waitJob('scan');
}
async function waitJob(mode,boot=false){
 if(inFlight)return;
 inFlight=true;
 try{
  let st;
  do {
    st=await api('status');
    if(st.job==='idle')break;
    mode=st.job;
    const scan=mode==='scan',pct=st.total?Math.floor(100*st.done/st.total):0;
    if(!m.open||!$('#meter'))show(`<div class="loading"><img src="static/logo.svg" width="48"><h2>${scan?'正在核对商品图片':'正在整理副本'}</h2><p id="file"></p><progress id="meter" value="0" max="100"></progress><div class="line"><span id="count"></span><span class="push"></span><span id="percent"></span></div>${scan?button('cancel','取消核对','bare'):''}</div>`,'progress');
    $('#meter').value=pct;$('#file').textContent=st.label;$('#count').textContent=pretty(st.done)+' / '+pretty(st.total);$('#percent').textContent=pct+'%';
    await sleep(200);
  }while(true);
  lastOut=st.out;m.close();
  if(st.error&&!boot)throw Error(st.error);
  if(mode==='export'&&st.export&&!boot){
    const o=st.export;
    pop('导出完成',`<div class="success">${icon('CircleCheck',32)}<div><h3>${o.onlyReport?'仅导出报告，未复制图片':o.products+' 款商品，'+o.copied+' 张图片副本'}</h3><p>${o.pending} 款未放行，已列入核对报告。</p></div></div>
    <div class="note">${esc(o.folder)}</div><p>核对报告.xlsx　/　看图复核.html${o.onlyReport?'':'　/　已通过图片'}</p>`,button('close','完成','outline')+button('reveal',icon('FolderOpen')+' 打开结果目录','primary'));afterExport();return;
  }
  batch=await api('result');if(!batch)throw Error(st.error||'无法载入批次，请新建核对。');
  filter=batch.rows.some(needsReview)?'pending':'all';
  $('#actor').value=batch.demo?'演示员':(sessionStorage.getItem('reviewer')||'');
  observations.clear();boardActive=false;
  focusId=-1;imgIndex=0;issue=query='';render();
  if(batch.restored)toast('已恢复 '+batch.restored+' 条复核记录');
  if(batch.restoreError)toast('旧记录无法读取，已安全重置，请重新复核。');
 }finally{inFlight=false}
}
function openGallery(mode){
 const free=unused();
 galleryMode=mode;
 checked=new Set();
 galleryText='';
 limit=60;
 const r=batch.rows[focusId],modify=mode==='edit';
 pop(modify?'选择图片　'+esc(r.sku):'图片库',`<div class="tools"><label class="search">${icon('Search',17)}<input id="gsearch" placeholder="搜索文件名或识别品类"></label>
 <select id="scope"><option value="free">未匹配 (${free.length})</option>${modify?'<option value="own">当前商品</option>':''}<option value="all">全部图片 (${batch.pics.length})</option></select></div>
 <p>${modify?'勾选要用于本款的完整图片组。确认后按人工选择导出，保留原始核对依据。':'点击图片可放大查看。在商品详情中点「更换图片」或「选择补图」可手动关联。'}</p>
 <div id="grid"></div>`,modify?`<span id="chosen"></span><span class="push"></span>${button('close','取消','outline')}${button('use','确认采用','primary','disabled')}`:button('close','返回','outline'),'large');
 if(!free.length)$('#scope').value=modify?'own':'all';
 grid()
}
function grid(){
 const scope=$('#scope').value;
 const r=batch.rows[focusId],modify=galleryMode==='edit';
 const pics=(scope==='free'?unused():scope==='own'?[...new Set(r.photos.concat(r.selected))].map(pFor):batch.pics).filter(p=>(p.path+p.category).toLowerCase().includes(galleryText.toLowerCase()));
 const suggestions=new Map((modify?r.suggestions:[]).map(x=>[x.id,x.score]));
 if(modify)pics.sort((a,b)=>(suggestions.get(b.id)||0)-(suggestions.get(a.id)||0));
 const other=new Map();
 if(modify)batch.rows.forEach(row=>{if(row!==r)row.selected.forEach(i=>other.set(i,row.sku))});
 $('#grid').innerHTML=pics.slice(0,limit).map(p=>{
 const picked=checked.has(p.id);
 return button(modify?'toggle':'inspect',img(p)+txt(p.path)+`<small>${esc(p.bad||other.get(p.id)||[p.category,p.color?p.color+'色':''].filter(Boolean).join(' / ')||'可预览')}</small>${suggestions.has(p.id)?`<small class="matchLine">与标准图相似度 ${suggestions.get(p.id).toFixed(2)}</small>`:''}${picked?icon('CircleCheck',20):''}`,'option '+(picked?'picked':''),`data-id="${p.id}" ${p.bad||other.has(p.id)?'disabled':''}`)
 }).join('')+(pics.length>limit?button('more','加载更多','outline'):'')||'<p>没有符合条件的图片。</p>';
 if(modify){$('#chosen').textContent='已选 '+checked.size+' 张'+(r.need?'，需要 '+r.need+' 张':'');$('[data-do="use"]').disabled=checked.size<Math.max(1,r.need)}
}
function hold(){
 pop('标记待补换',`<h3>${esc(batch.rows[focusId].name)}</h3><p>这款商品将列入待处理清单，暂不整理图片副本。</p><label>给同事或供应商的备注（可选）<textarea maxlength="300" id="memo" rows="3" placeholder="例如，请补一张白底正面图"></textarea></label>`,button('close','取消','outline')+button('held','确认待补换','primary'));
}
function zoom(id,back=false,ref=false){
 const p=ref?batch.refs[id]:pFor(id);
 pop((ref?'标准图　':'')+esc(p.path),`<img class="full" src="${ref?refUrl(id,'view'):picUrl(id,'view')}" alt="大图预览">`,button(back?'gallery':'close','返回','outline'),'zoomed');
}
function help(){
 pop('图核 2.0 使用说明',`<h3>01　商品表、来图与标准图</h3><p>请填商品编码或名称。支持 SH-1024_01.jpg、编码目录，或表中指定文件名（多张用分号分隔）。标准图库可选，请使用已确认的独立图片，按商品编码命名。应有图数按可读且内容不重复的图片统计。</p>
 <h3>02　选择审核方式</h3><p>新批次默认逐款确认。快速或标准模式在初检未见异常的商品中分别抽 5% 或 20%，向上取整。完成抽检后才允许导出副本。未见异常的商品被退回或改选图片时，全批转为逐款复核。</p>
 <h3>03　整批看图和复核</h3><p>红色为异常，橙色为存疑。可从整批看图进入详情，左右键切换同款图片，上下键切换商品。选图将重新核对，冲突仍在时需要填写核实依据。双人模式用两个不同的本地署名初审和终审，未接入公司身份验证。</p>
 <h3>04　按结果放行</h3><p>可随时只导出报告。图片副本仅包含已满足当前审核规则的商品，待核、待补换、待终审均排除。文件变动后请重新导入。原始记录、处理人、时间、原因和图片去向均写入 Excel。</p>
 <div class="note">图片与表示例仅用于演示。外观相似度是对照线索，颜色、标签需要分别看。AI 细看使用本机可选模型，仅供参考，无法凭外形保证型号或真伪。</div>`,button('demo','重新体验演示','outline')+button('close','知道了','primary'),'large')
}

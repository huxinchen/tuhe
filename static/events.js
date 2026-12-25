$('#help').insertAdjacentHTML('afterbegin',icon('CircleHelp',17));
$('#create').insertAdjacentHTML('afterbegin',icon('Plus',17));
const actions={
 help,new:()=>{form={ai:true};newCheck()},close:()=>{boardActive=false;m.close()},evidence,history,describe,
 board:()=>board(),bfilter:b=>{boardFilter=b.dataset.k;boardPage=0;boardScroll=0;board(false)},
 bprev:()=>{boardPage--;boardScroll=0;board(false)},bnext:()=>{boardPage++;boardScroll=0;board(false)},
 bopen:b=>{boardActive=false;m.close();filter='all';issue=query='';focusId=+b.dataset.id;imgIndex=0;render();change(focusId)},
 bzoom:b=>{boardScroll=m.scrollTop;zoom(+b.dataset.id,false,!!b.dataset.ref);$('.mfoot button').dataset.do='backBoard'},
 backBoard:()=>board(false),bpass:async b=>{boardScroll=m.scrollTop;focusId=+b.dataset.id;await verifySelection(batch.rows[focusId].photos,'keep','board')},
 risk:b=>{filter='all';issue=b.dataset.k;query='';focusId=-1;render()},
 sample:()=>{filter='pending';issue='抽检项';query='';focusId=-1;render()},
 filter:b=>{filter=b.dataset.k;query=issue='';focusId=-1;imgIndex=0;render()},
 all:()=>{filter='all';query=issue='';focusId=-1;render()},
 row:b=>change(+b.dataset.id),prev:()=>step(-1),next:()=>step(1),
 pagePrev:()=>change(visible[(page-1)*50]?.id),pageNext:()=>change(visible[(page+1)*50]?.id),
 thumb:b=>{imgIndex=+b.dataset.n;detail()},
 zoom:b=>zoom(+b.dataset.id,false),inspect:b=>zoom(+b.dataset.id,true),zoomref:b=>zoom(+b.dataset.id,false,true),
 gallery:()=>openGallery('view'),replace:()=>openGallery('edit'),more:()=>{limit+=60;grid()},
 toggle:b=>{const id=+b.dataset.id;if(checked.has(id))checked.delete(id);else checked.add(id);grid()},
 use:()=>verifySelection([...checked],'keep','gallery'),hold:()=>{if(requireActor())hold()},held:()=>decide('hold',[],$('#memo').value),
 keep:confirmKeep,confirmed:()=>{if(focusId===approval.rid)return decide(approval.action,approval.ids,$('#reason').value.trim()||approval.memo)},
 final:()=>verifySelection(batch.rows[focusId].selected,'final'),undo:()=>decide(''),
 pickref:()=>loadPart('standard'),noref:()=>{form.ref=null;newCheck()},
 picktable:()=>loadPart('table'),pickfolder:()=>loadPart('folder'),update:()=>loadPart('preview'),start:startScan,
 example:async()=>{form={...await api('example',{}),ai:true};newCheck()},
 demo:async()=>{await api('demo',{});await waitJob('scan')},cancel:async b=>{b.disabled=true;await api('cancel',{})},
 export:chooseExport,dest:async()=>{lastOut=(await api('dest',{})).out;$('#out').textContent=lastOut},
 save:()=>sendExport(false),report:()=>sendExport(true),
 reveal:()=>api('reveal',{})
};
document.addEventListener('click',async e=>{
 if(e.target===m&&!inFlight&&e.clientX<m.getBoundingClientRect().left){boardActive=false;m.close()}
 const b=e.target.closest('[data-do]');
 if(!b||b.disabled||b.getAttribute('aria-busy'))return;
 b.setAttribute('aria-busy','true');
 try{await actions[b.dataset.do](b)}
 catch(e){boardActive=false;error(e)}finally{b.removeAttribute('aria-busy')}
});
document.addEventListener('input',e=>{
 const b=e.target;
 if(b.id==='reason'&&approval?.required)$('[data-do="confirmed"]').disabled=!b.value.trim();
 if(b.id==='search'){query=b.value;focusId=-1;refreshList()}
 if(b.id==='gsearch'){galleryText=b.value;limit=60;grid()}
});
document.addEventListener('change',e=>{
 const b=e.target;
 if(b.id==='issues'){issue=b.value;focusId=-1;refreshList()}
 if(b.id==='policy'){form.policy=b.value;$('#policyHint').textContent=policyHints[b.value]+' 标准图按编码命名，可放入同编码子目录。'}
 if(b.id==='useAI')form.ai=b.checked;
 if(b.id==='sheet'){$('#header').value='';loadPart('preview')}
 if(b.dataset.col){form.t.mapping[b.dataset.col]=Number(b.value);preview()}
 if(b.id==='scope'){limit=60;grid()}
});
document.addEventListener('keydown',e=>{
 if(m.open||!batch||['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return;
 if(['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();step(e.key==='ArrowUp'?-1:1)}
 if(focusId>=0&&['ArrowLeft','ArrowRight'].includes(e.key)){
   e.preventDefault();const n=pick(batch.rows[focusId]).length;
   if(n>1){imgIndex=(imgIndex+(e.key==='ArrowLeft'?-1:1)+n)%n;detail();$('.strip .on')?.scrollIntoView({block:'nearest',inline:'nearest'})}
 }
});
m.addEventListener('cancel',e=>{if(inFlight)e.preventDefault();else boardActive=false});
waitJob('scan',true).catch(error);

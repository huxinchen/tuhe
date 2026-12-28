'use strict';
const en = document.documentElement.lang === 'en';
const quiz=en?[
 {sku:'SH-1024',title:'Running shoes',spec:'Red',left:['shoe-red','Reference'],right:['shoe-blue','Supplier'],answers:['Wrong color','Wrong model','Approve'],correct:0,explain:'A similarity of 0.98 can hide a color mismatch. The supplier photo shows a blue shoe.'},
 {sku:'PC-2016',title:'Phone case',spec:'iPhone 16',left:['','Catalog','iPhone 16'],right:['case','Packaging'],answers:['Approve','Duplicate','Wrong model'],correct:2,explain:'The packaging says iPhone 15. Check with your supplier.'},
 {sku:'HP-5050',title:'Headphones',spec:'Orange',left:['','Catalog','Orange'],right:['headphones','Supplier'],answers:['Missing','Looks good','Wrong item'],correct:1,explain:'The headphones match the listing. Full review still requires approval.'},
 {sku:'BG-4012',title:'Backpack',spec:'Black',left:['bag','Front 01'],right:['bag','Front 02'],answers:['Wrong color','Duplicate','Keep both'],correct:1,explain:'These files match byte for byte. Keep one copy.'}
]:[
 {sku:'SH-1024',title:'轻量缓震运动鞋',spec:'红色',left:['shoe-red','标准图'],right:['shoe-blue','供应商来图'],answers:['颜色不符','型号不符','可以采用'],correct:0,explain:'外观相似度达 0.98，但来图是蓝鞋。主色单独核对，能发现这种同款异色。'},
 {sku:'PC-2016',title:'硅胶手机壳',spec:'iPhone 16',left:['','商品表要求','iPhone 16'],right:['case','包装图'],answers:['可以采用','图片重复','型号不符'],correct:2,explain:'包装写着 iPhone 15，表里是 16。应先退回核实，不能只凭外形判断机型。'},
 {sku:'HP-5050',title:'无线头戴耳机',spec:'橙色',left:['','商品表要求','橙色耳机'],right:['headphones','供应商来图'],answers:['缺少图片','未见明显异常','品类不符'],correct:1,explain:'橙色头戴耳机与表格一致。当前检查项未见异常，默认全检仍需要人工确认。'},
 {sku:'BG-4012',title:'通勤双肩包',spec:'黑色',left:['bag','正面图 01'],right:['bag','正面图 02'],answers:['颜色不符','重复图片','两张都留'],correct:1,explain:'这两份文件内容完全相同。整理时采用一份即可。仅仅角度相似的照片需要人工判断。'}
];
const q=document.querySelector('#question'),meter=document.querySelector('.meter'),number=document.querySelector('#number');
let index=0,score=0,answered=false;
function panel([pic,label,word]){
 return `<figure><figcaption>${label}</figcaption>${pic?`<img src="media/${pic}.png" alt="${label}，${quiz[index].title}">`:`<b>${word}</b>`}</figure>`;
}
function show(){
 const item=quiz[index];answered=false;
 number.textContent='0'+(index+1)+' / 04';
 meter.innerHTML=quiz.map((_,i)=>`<i class="${i<=index?'on':''}"></i>`).join('');
 q.innerHTML=`<div class="product"><b>${item.title} · ${item.spec}</b><code>${item.sku}</code></div>
 <div class="compare">${panel(item.left)}${panel(item.right)}</div>
 <div class="response"><p>${en?'What do you see?':'这款商品应该怎么处理？'}</p><div class="choices">${item.answers.map((a,i)=>`<button data-answer="${i}">${a}</button>`).join('')}</div></div>`;
}
function end(){
 number.textContent=en?'Done':'已完成';
 q.innerHTML=en?`<div class="result"><div>Review complete</div><strong>${score}<small> / 4</small></strong><p>Look for color conflicts, model mismatches and duplicates.</p><a class="primary" href="https://github.com/huxinchen/tuhe" target="_blank" rel="noopener noreferrer">Star Tuhe on GitHub ↗</a><div><button id="again">Try again</button><button id="share">Copy link</button></div><span id="copied" role="status"></span></div>`:`<div class="result"><div>模拟核对完成</div><strong>${score}<small> / 4</small></strong><p>这四款有错色、错型号和重复图片。整批示例中还有一件白衬衫缺图。</p><a class="primary" href="https://github.com/huxinchen/tuhe">在 GitHub 收藏图核 ↗</a><div><button id="again">再试一次</button><button id="share">复制挑战链接</button></div><span id="copied" role="status"></span></div>`;
 q.querySelector('#again').focus({preventScroll:true});
 inviteAfterExport();
}
q.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.answer!==undefined&&!answered){
  answered=true;
  const item=quiz[index],ok=+b.dataset.answer===item.correct;if(ok)score++;
  q.querySelector('.response').innerHTML=`<div class="feedback"><p><b class="${ok?'right':'wrong'}">${en?(ok?'Correct':'Look again'):ok?'答对了':'再看一眼'} · ${item.answers[item.correct]}</b>${item.explain}</p><button id="next">${en?(index===3?'Results':'Next'):index===3?'看结果':'下一款'} →</button></div>`;
  q.querySelector('#next').focus({preventScroll:true});
 }else if(b.id==='next'){
  index++;if(index===quiz.length)return end();show();q.querySelector('button').focus({preventScroll:true});
 }else if(b.id==='again'){index=0;score=0;show();q.querySelector('button').focus({preventScroll:true})}
 else if(b.id==='share'){
  const url=en?'https://huxinchen.github.io/tuhe/en.html#quiz':'https://huxinchen.github.io/tuhe/#quiz',status=q.querySelector('#copied');
  try{await navigator.clipboard.writeText(url);status.textContent=en?'Copied!':'已复制，发给同事试试。'}catch{status.textContent=url}
 }
});
show();
const video=document.querySelector('video'),jump=[...document.querySelectorAll('[data-time]')];
jump.forEach(button=>button.addEventListener('click',()=>{
 video.currentTime=Number(button.dataset.time);video.play().catch(()=>{video.controls=true});
 if(innerWidth<800)video.scrollIntoView({block:'center'});
}));
video.addEventListener('timeupdate',()=>{
 const active=jump.filter(x=>Number(x.dataset.time)<=video.currentTime+.05).pop();
 jump.forEach(x=>x.classList.toggle('playing',active===x));
});

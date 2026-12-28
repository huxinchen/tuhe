// One optional invitation per project and browser. No login, analytics or API calls.
function starInvite(project, color) {
  const repo = 'https://github.com/huxinchen/' + project;
  const key = 'hxc.' + project + '.star.seen';
  const english = () => document.documentElement.lang.startsWith('en');
  const t = (zh, en) => english() ? en : zh;
  let shown = false;
  let current;
  let target;
  function seen() {
    if (shown) return true;
    try { return localStorage.getItem(key) === '1'; } catch { return false; }
  }
  function remember() {
    shown = true;
    try { localStorage.setItem(key, '1'); } catch { /* session only */ }
  }
  const style = document.createElement('style');
  style.textContent = `
  a.repo-star, .star-box .star-open, .star-box .star-direct {
    display:inline-flex;align-items:center;justify-content:center;gap:6px;
    color:${color};background:#fff;border:1px solid #ccdcd8;text-decoration:none;
    border-radius:9px;min-height:34px;padding:6px 12px;font-family:inherit;line-height:1.35;
    font-size:14px;font-weight:600;white-space:nowrap;box-sizing:border-box
  }
  a.repo-star::before,.star-box .star-open::before {content:'★';color:#b57105;font-size:17px;line-height:1}
  a.repo-star:hover,.star-box .star-direct:hover{background:#f2f6fa;border-color:${color}}
  .star-box {box-sizing:border-box;padding:22px;border:1px solid #d6e2e2;border-radius:16px;
    background:#fff;color:#162c37;font:14px/1.6 system-ui,"Microsoft YaHei",sans-serif;
    width:min(420px,calc(100vw - 28px));text-align:left;box-shadow:0 12px 48px #08273424}
  dialog.star-box{margin:auto;max-height:90dvh;overflow:auto}
  dialog.star-box::backdrop{background:#0a1b2c73}
  aside.star-box{position:fixed;right:16px;bottom:16px;z-index:1600;width:min(400px,calc(100vw - 32px));padding:17px}
  .star-box .star-title{display:block;font-size:18px;line-height:1.4;padding-right:32px;letter-spacing:0}
  .star-box p{color:#52626b;font:inherit;margin:8px 0 16px;white-space:normal}
  .star-box .star-row{display:flex;gap:8px;flex-wrap:wrap}
  .star-box .star-open,.star-box .star-direct{flex:1;min-height:40px}
  .star-box .star-open{background:${color};border-color:${color};color:white}
  .star-box .star-open:hover{filter:brightness(.92)}
  .star-box .star-open::before{color:#ffda7b}
  .star-box .star-close,.star-box .star-skip{display:inline-flex;align-items:center;justify-content:center;cursor:pointer;
    color:#455d69;min-width:0;min-height:0;margin:0;background:transparent;border:0;border-radius:6px;text-decoration:none;
    padding:0;font:inherit;box-shadow:none}
  .star-box .star-close{position:absolute;right:10px;top:9px;width:34px;height:34px;font-size:22px}
  .star-box .star-skip{margin-top:12px;font-size:13px}
  .star-box .star-close:hover,.star-box .star-skip:hover {color:${color};background:#eef4f7}
  .star-box :focus-visible,a.repo-star:focus-visible{outline:2px solid ${color};outline-offset:2px}
  @media(max-width:630px){a.repo-star{padding:5px 8px;gap:4px;font-size:12px;min-height:31px}}
  @media(max-width:370px){.star-box .star-row{flex-direction:column}.star-box .star-row a{flex:auto}}
  `;
  document.head.append(style);
  function dismiss(){
    if (!current) return;
    if (current.open) current.close();
    current.remove();
    current = null;
  }
  function paint() {
    const box = current;
    if (!box) return;
    box.replaceChildren();
    function create(parent, tag, cls, text) {
      const el=document.createElement(tag);
      el.className='star-'+cls;
      el.textContent=text;
      parent.append(el);
      return el;
    }
    const heading = create(box,'strong','title',t('这个工具对你有帮助吗？','Finding this tool useful?'));
    heading.id='star-heading';
    box.setAttribute('aria-labelledby',heading.id);
    const close=create(box,'button','close','×');
    close.type='button';
    close.setAttribute('aria-label',t('关闭','Close'));
    close.onclick=dismiss;
    create(box,'p','description',t('欢迎在 GitHub 仓库右上角点 Star，支持后续更新。'+(target?'也可以直接下载。':''),'A star on GitHub helps others discover this project.'+(target?' You can also download it directly.':'')));
    const row=create(box,'div','row','');
    const open=create(row,'a','open',t('去 GitHub 点 Star','Star on GitHub'));
    open.href=repo;
    open.target='_blank';
    open.rel='noopener noreferrer';
    if (target) {
      const next=create(row,'a','direct',t('直接下载','Download now'));
      const skip=create(box,'a','skip',t('已经点过了，继续下载','Already starred · Continue'));
      for (const link of [next,skip]) {
        link.href=target;
        link.target='_blank';
        link.rel='noopener noreferrer';
        link.onclick=()=>setTimeout(dismiss,0);
      }
    } else {
      open.onclick=()=>setTimeout(dismiss,0);
      const skip=create(row,'button','direct',t('已经点过了','Already starred'));
      skip.type='button';
      skip.onclick=dismiss;
    }
  }
  function offer(href) {
    if (seen()) return false;
    const box=document.createElement(href?'dialog':'aside');
    if (href && !box.showModal) return false;
    box.className='star-box';
    if (!href) box.setAttribute('role','status');
    current=box;
    target=href;
    paint();
    document.body.append(box);
    if (href) {
      box.addEventListener('cancel',dismiss);
      box.showModal();
    }
    remember();
    return true;
  }
  document.addEventListener('click',event=>{
    const link=event.target.closest('a');
    if (!link || event.defaultPrevented) return;
    if (link.href===repo && !link.closest('.star-box')) {remember();dismiss();}
    if(!link.hasAttribute('data-star-download')||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
    if (offer(link.href))event.preventDefault();
    else if(current && !target)dismiss();
  });
  document.addEventListener('keydown',event=>{
    if (event.key==='Escape'&&current&&!target)dismiss();
  });
  new MutationObserver(paint).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  return () => offer(null);
}
const inviteAfterExport = starInvite('tuhe', '#294fca');

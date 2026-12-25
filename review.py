"""Review policy is enforced here, outside the browser."""
import hashlib, math, unicodedata
from datetime import datetime

POLICIES={'strict':'逐款全检','standard':'标准抽检 20%','quick':'快速抽检 5%','dual':'双人复核'}
ACTIONS={'keep':'确认采用','hold':'退回补换','first':'初审通过','final':'终审通过','':'撤销','escalate':'扩大为全检'}
UNCERTAIN={'颜色待核','缺标准图','标准图待核','图数待核','款式待核','品类待核','品类疑似不符','型号待核','外观差异较大','疑似重图','多图待核','证据不足','标准图色差','识别失败'}
def state(r):
    if r['decision']: return r['decision']
    return 'pending' if r['issues'] or r.get('required',True) else 'clear'

def approved(r):
    return state(r) in ('keep','clear') and bool(r['selected'])

def setup(batch,policy):
    if policy not in POLICIES: raise ValueError('审核方式无效，请重新选择。')
    batch.update(policy=policy,policyName=POLICIES[policy],escalated=False,log=[],version=0,stale=False)
    clean=[]
    for r in batch['rows']:
        bad=r['issues']
        risk='uncertain' if bad and set(bad)<=UNCERTAIN else 'problem' if bad else 'normal'
        r.update(risk=risk,sampled=False,required=bool(bad or policy in ('strict','dual')),
                 actor='',reviewedAt='',firstActor='',firstAt='',selected=[],decision='',memo='',reviewChecks=[])
        if not bad: clean.append(r)
    rate={'quick':.05,'standard':.20}.get(policy,0)
    if rate:
        # Stable pseudo-random ranking across reimports. Editing the reviewer's name cannot redraw the sample.
        def rank(r):
            return hashlib.sha256((r['sku']+'\n'+'\n'.join(batch['pics'][i]['digest'] for i in r['photos'])).encode()).digest()
        for r in sorted(clean,key=rank)[:math.ceil(len(clean)*rate)]:
            r.update(sampled=True,required=True)
    for r in clean:
        if not r['required']:r['selected']=r['photos'].copy()
    refresh(batch)

def refresh(batch):
    rows=batch['rows']
    sample=[r for r in rows if r['sampled']]
    open_sample=sum(state(r)!='keep' for r in sample)
    blocked=bool(open_sample and not batch['escalated']) or batch['stale']
    for r in rows:
        r['release']=approved(r) and not blocked
    batch['summary']=dict(total=len(rows),sample=len(sample),openSample=open_sample,
            pending=sum(state(r)=='pending' for r in rows),second=sum(state(r)=='first' for r in rows),
            hold=sum(state(r)=='hold' for r in rows),automatic=sum(state(r)=='clear' for r in rows),
            manual=sum(state(r)=='keep' for r in rows),blocked=blocked,
            passed=sum(r['release'] for r in rows),
            copied=sum(len(r['selected']) for r in rows if r['release']),
            done=sum(bool(r['decision'] in ('keep','hold')) for r in rows),
            required=sum(r['required'] for r in rows),
            reviewed=sum(r['required'] and r['decision'] in ('keep','hold') for r in rows))
    return batch['summary']

def namekey(s):
    return ''.join(unicodedata.normalize('NFKC',s).casefold().split())

def validate(batch,r,ids):
    if not r['sku']: raise ValueError('缺少编码，请先补充源表。')
    if not ids: raise ValueError('请至少选一张可用图片。')
    if r['need'] and len(ids)<r['need']:
        raise ValueError(f"本款至少需要 {r['need']} 张，当前只有 {len(ids)} 张。请补齐或标记待补换。")
    others={i for row in batch['rows'] if row is not r for i in row['selected']}
    seen=set()
    for i in ids:
        if type(i)!=int or not 0<=i<len(batch['pics']): raise ValueError('图片不存在。')
        p=batch['pics'][i]
        if p['bad']: raise ValueError('无法采用损坏文件。')
        if p['digest'] in seen:raise ValueError('相同文件只保留一份。')
        seen.add(p['digest'])
        if i in others:raise ValueError('该图片已被其他商品采用。请先撤销或退回原商品。')

def act(batch,rid,action,selected=(),memo='',actor='',checks=(),when=None):
    if batch['stale']:raise ValueError('输入已发生变化，请重新核对。')
    rows=batch['rows']
    if type(rid)!=int or not 0<=rid<len(rows):raise ValueError('请选择有效商品。')
    r=rows[rid]
    if action not in ('keep','hold','final',''):raise ValueError('不支持的审核操作。')
    actor=str(actor).strip()[:36]
    if not namekey(actor): raise ValueError('请先填写复核人姓名或工号。')
    memo=str(memo).strip()[:300]
    when=when or datetime.now().astimezone().isoformat(timespec='seconds')
    d=action
    stage=state(r)
    if action=='final':
        if batch['policy']!='dual' or stage!='first': raise ValueError('请先完成初审。')
        if namekey(actor)==namekey(r['firstActor']):raise ValueError('终审人必须与初审人不同。')
        if selected and list(selected)!=r['selected']:raise ValueError('换图后需要重新初审。')
        ids=r['selected'].copy()
        validate(batch,r,ids)
        checks=r['reviewChecks']
        memo=memo or r['memo']
        d='keep'
    elif action=='keep':
        if stage in ('first','keep'): raise ValueError('更改已审核的选图前请先撤销。')
        ids=list(selected)
        validate(batch,r,ids)
        if checks and not memo:raise ValueError('仍有冲突，请写明人工核实依据。')
        if batch['policy']=='dual': d='first'
    elif action=='hold': ids=[]
    else:
        if not r['decision']:raise ValueError('当前没有可撤销的操作。')
        ids=[] if r['required'] else r['photos'].copy()
        if ids:validate(batch,r,ids)
        memo=''
    # A manual rejection or replacement of an initially clean row invalidates automatic release.
    expand=(batch['policy'] in ('quick','standard') and not batch['escalated'] and not r['issues']
            and (action=='hold' or action=='keep' and set(ids)!=set(r['photos'])))
    if expand:
        batch['escalated']=True
        for row in rows:
            row['required']=True
            if not row['decision']:row['selected']=[]
    if action!='final':
        r.update(firstActor=actor if d=='first' else '',firstAt=when if d=='first' else '')
    r.update(decision=d,selected=ids,memo=memo,actor=actor if d else '',reviewedAt=when if d else '',reviewChecks=list(checks))
    ev=dict(id=rid,action=action,step='first' if d=='first' else action,actor=actor,when=when,
            selected=ids,memo=memo,checks=list(checks),expanded=expand)
    batch['log'].append(ev)
    batch['version']+=1
    refresh(batch)
    return r

def restore(batch,events):
    for e in events:
        act(batch,e['id'],e['action'],e['selected'],e['memo'],e['actor'],e.get('checks',[]),e['when'])
    return sum(bool(r['decision']) for r in batch['rows'])

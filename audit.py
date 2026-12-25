"""Pure batch logic and review actions used by the desktop UI and smoke tests."""
import hashlib, io, re, time
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageOps
import vision,reference,review
from review import approved,state
from catalog import issue,records,bind,walk

def unique(values): return list(dict.fromkeys(values))

def load_pic(data):
    with Image.open(io.BytesIO(data)) as source:
        if source.width*source.height>70000000: raise ValueError("超过 7000 万像素")
        size=f"{source.width} × {source.height}"
        source.draft("RGB",(960,960))
        source.thumbnail((1280,1280))
        im=ImageOps.exif_transpose(source)
        if 'A' in im.getbands() or 'transparency' in im.info:
            im=im.convert('RGBA')
            bg=Image.new('RGB',im.size,'white')
            bg.paste(im,mask=im.getchannel('A'))
            im=bg
        return im.convert("RGB"),size

def jpeg(im,n):
    tile=im.copy()
    tile.thumbnail((n,n))
    f=io.BytesIO()
    tile.save(f,format="JPEG",quality=87)
    return f.getvalue()

def source_bytes(folder,pic):
    path=folder/pic['path']
    if not path.resolve().is_relative_to(folder) or path.is_symlink(): raise ValueError('图片路径已变化')
    if path.stat().st_size>128*1024**2: raise ValueError('图片文件超过 128 MB')
    data=path.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    if pic['digest'] and digest!=pic['digest']: raise ValueError('图片已更改，请重新核对。')
    pic['digest']=digest
    return data

def measure(r,p,ai):
    f=p['path']
    if p['bad']:
        issue(r,'图片损坏',f+' 无法检查，'+p['bad'])
        return
    if p.get('failures'):
        issue(r,'识别失败',f+' 的'+'、'.join(p['failures'])+'识别失败，请人工核对。')
    if r['color']:
        opts=vision.colors(r['color'])
        if not opts or not p['color'] or p['share']<.46 or len(opts)>1:
            issue(r,'颜色待核',f+' 的主色或表格颜色不明确，请人工核实。')
        elif p['color'] not in opts:
            issue(r,'颜色不符',f+' 主色为'+p['color']+'色，商品表填写'+r['color']+'。')
    if r['model']:
        val,reason=vision.compare_model(r['model'],p['ocr'])
        if reason: issue(r,reason,f+' 图中文字为「'+val[:100]+'」，表中型号为 '+r['model']+'。')
    expected=vision.expected(r['name'])
    if ai and expected is not None:
        label=vision.LABELS[expected][0]
        if p['category']!=label:
            if p['gap']>=.014 and p['score']>=.21 and p['category']!='其他':
                issue(r,'品类疑似不符',f+' 可能是'+p['category']+'，商品名指向'+label+'。')
            else: issue(r,'品类待核',f+' 无法确认是否为'+label+'。')
        elif p['score']<.18 or p['gap']<.003: issue(r,'品类待核',f+' 的品类识别不确定。')

def run(table,folder,mapping,ai=True,progress=lambda *a:None,files=None,*,standard=None,policy='strict',features=None):
    start=time.perf_counter()
    folder=Path(folder).resolve()
    files=walk(folder) if files is None else files
    rows=records(table,mapping)
    pics=bind(rows,files)
    if standard:
        standard=Path(standard).resolve()
        if folder.is_relative_to(standard) or standard.is_relative_to(folder):
            raise ValueError('来图和标准图请放在互不包含的两个文件夹内。')
        refs=reference.attach(rows,walk(standard))
        if not refs:raise ValueError('标准图库为空，请选择含有效图片的目录。')
    else:
        refs=[]
        for r in rows:r.update(reference.empty())
    if features is None:features={}
    total=len(pics)+len(refs)
    sketches={}
    cache={}
    hashes=defaultdict(list)
    thumbs={}
    for i,p in enumerate(pics):
        progress(i,total,p['path'])
        ocr=any(rows[o]['model'] for o in p['owners'])
        try:
            data=source_bytes(folder,p)
            digest=p['digest']
            prev=cache.get(digest)
            if prev and (not ocr or prev.get('read')):
                p.update(prev)
                hashes[digest].append(i)
                continue
            im,size=load_pic(data)
        except (OSError,ValueError,SyntaxError,Image.DecompressionBombError,OverflowError,TypeError) as exc:
            p['bad']=str(exc) if isinstance(exc,ValueError) else '文件损坏、无权限或格式不受支持'
            continue
        failures=[]
        def infer(name,fn,fallback):
            try:return fn(im)
            except MemoryError:raise
            except Exception:
                failures.append(name)
                return fallback
        kind,gap,score=infer('品类',vision.category,('',0,0)) if ai else ('',0,0)
        color,share=infer('颜色',vision.dominant,('',0))
        if refs: features[digest]=infer('标准图比对',reference.embed,None)
        sketches[digest]=reference.signature(im)
        info=dict(size=size,category=kind,gap=gap,score=score,color=color,share=share,
                  ocr=infer('型号文字',vision.read_label,'') if ocr else '',read=ocr,failures=failures)
        p.update(info)
        cache[digest]=info
        hashes[digest].append(i)
        thumbs[digest]=jpeg(im,160)
    for j,p in enumerate(refs):
        progress(len(pics)+j,total,'标准图 '+p['path'])
        try:
            data=source_bytes(standard,p)
            im,p['size']=load_pic(data)
        except (OSError,ValueError,SyntaxError,Image.DecompressionBombError,OverflowError,TypeError):
            p['bad']='标准图无法读取'
            continue
        try:
            if p['digest'] not in features: features[p['digest']]=reference.embed(im)
            if features[p['digest']] is None:raise ValueError('缺少特征')
            p['color'],p['share']=vision.dominant(im)
        except MemoryError:raise
        except Exception:
            p['bad']='无法识别标准图'
            continue
        thumbs[p['digest']]=jpeg(im,160)
    for group in hashes.values():
        if len(group)<2: continue
        owners=unique(o for i in group for o in pics[i]['owners'])
        for pos,i in enumerate(group):
            pics[i]['dup']=pics[group[0] if pos else group[1]]['path']
        for o in owners:
            r=rows[o]
            if len(owners)>1: issue(r,'跨款同图','与 '+next((rows[u]['sku'] or '未填编码' for u in owners if u!=o),'其他款')+' 有完全相同的图片。')
            if sum(o in pics[i]['owners'] for i in group)>1: issue(r,'重复图片','同一商品有多张文件内容完全相同的图片，整理时每组仅保留一份。')
            elif len(owners)==1: issue(r,'重复图片','未关联的文件中存在相同的图片。')
    for r in rows:
        r['focus']=None
        for i in r['photos']:
            count=len(r['notes'])
            measure(r,pics[i],ai)
            if r['focus'] is None and len(r['notes'])>count: r['focus']=i
        r['checked']=['文件关联','重复检查']+(['主色'] if r['color'] else [])+(['型号文字'] if r['model'] else [])+(['品类'] if ai and vision.expected(r['name']) is not None else [])
        reference.near(r,pics,sketches)
        valid={pics[i]['digest'] for i in r['photos'] if not pics[i]['bad']}
        if r['need']:
            r['checked'].append('图片数量')
            if len(valid)!=r['need']:issue(r,'图片数量不符',f"要求 {r['need']} 张，可读取且不重复的图片有 {len(valid)} 张。")
    if refs:reference.compare(rows,pics,refs,features)
    for r in rows:
        if not r['issues'] and not set(r['checked']) & {'主色','型号文字','品类','标准图外观'}:
            issue(r,'证据不足','只检查了文件，未取得可比对的商品特征，请看图确认。')
    progress(total,total,'完成')
    result=dict(rows=rows,pics=pics,refs=refs,standard=standard.name if standard else '',table=table['name'],sheet=table['sheets'][table['sheet']],folder=folder.name,
                ai=ai,elapsed=round(time.perf_counter()-start,2))
    review.setup(result,policy)
    return result,thumbs

def select(result,rid,action,indices=(),memo='',actor='本地测试'):
    return review.act(result,rid,action,indices,memo,actor)

def evidence(batch,r,ids,folder,features):
    """Recheck actual selected originals, including previously unassigned replacement images."""
    review.validate(batch,r,ids)
    probe=dict(r,issues=[],notes=[],focus=None,photos=ids)
    if not set(r['checked']) & {'主色','型号文字','品类','标准图外观'}:
        issue(probe,'证据不足','没有可比对的商品特征，请人工核实后说明依据。')
    other_digests={batch['pics'][i]['digest'] for row in batch['rows'] if row is not r for i in row['selected']}
    for i in ids:
        p=batch['pics'][i]
        if p['digest'] in other_digests:issue(probe,'跨款同图','其他款已选用相同内容的图片，请核实是否可以共用。')
        data=source_bytes(folder,p)
        if r['model'] and not p.get('read'):
            im,_=load_pic(data)
            try:p.update(ocr=vision.read_label(im),read=True)
            except MemoryError:raise
            except Exception:
                p.update(ocr='',read=True,failures=p.get('failures',[])+['型号文字'])
        measure(probe,p,batch['ai'])
        if r['refs']:
            match=reference.best(r,p,batch['refs'],features)
            if match:
                r['comparisons'][str(i)]=match
                reference.assess(probe,p,match)
                reference.check_color(probe,p,batch['refs'])
        other=[batch['rows'][j]['sku'] for j in p['owners'] if j!=r['id']]
        if other:issue(probe,'归属待核','该图片原关联其他商品 '+ '、'.join(other[:5])+'。')
    for k in ('跨款同图','编码重复','关联冲突','同名冲突','图数待核','标准图待核','缺标准图','证据不足','多图待核'):
        if k in r['issues']:issue(probe,k,'原始检查提示'+k+'，请核对归属和源表。')
    if '疑似重图' in r['issues'] and len(ids)>1: issue(probe,'疑似重图','请人工核实相似图片的细节和角度。')
    if r['need'] and len(ids)!=r['need']:issue(probe,'数量不符','最终选图数与表格要求不一致。')
    if '缺图' in r['issues'] and r['file'] and set(ids)==set(r['photos']):
        issue(probe,'缺图','指定的文件仍不完整，请核实是否采用现有图片。')
    return probe['notes']

"""Local reference matching. The score is cosine similarity, never a probability."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
from vision import session
from catalog import bind,issue,walk

@lru_cache(maxsize=1)
def encoder():
    return session("dinov2s.onnx")

def embed(im):
    tile=ImageOps.fit(im,(256,256),method=Image.Resampling.BICUBIC).crop((16,16,240,240))
    pixels=(np.asarray(tile,dtype='f')/255-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
    v=encoder().run(None,{'pixel_values':pixels.transpose(2,0,1)[None]})[0][0,0]
    norm=np.linalg.norm(v)
    if not norm>0 or not np.isfinite(norm): raise ValueError('无法提取标准图特征')
    return v/norm

def empty():
    return dict(refs=[],comparisons={},suggestions=[])

def attach(rows,files):
    # Reference files follow the SKU convention independently of supplier filenames.
    index=[dict(r,photos=[],file='',issues=[],notes=[],match='') for r in rows]
    refs=bind(index,files)
    for r,link in zip(rows,index):
        r.update(empty())
        r['refs']=link['photos']
        if r['refs'] and link['issues']: issue(r,'标准图待核','标准图存在同名文件、重复编码或归属冲突。')
    return refs

def best(r,p,refs,features):
    valid=[j for j in r['refs'] if not refs[j]['bad']]
    if not valid or p['bad'] or features.get(p['digest']) is None: return None
    cos,j=max((float(features[p['digest']]@features[refs[j]['digest']]),j) for j in valid)
    return {'ref':j,'score':round(max(-1,min(1,cos)),4)}

def assess(r,p,match):
    if match and match['score']<.78:
        reason='外观差异较大' if match['score']<.53 else '款式待核'
        issue(r,reason,f"{p['path']} 与最接近的标准图相似度为 {match['score']:.2f}。请对照版型、材质和拍摄角度。")

def check_color(r,p,refs):
    tones={refs[j]['color'] for j in r['refs'] if not refs[j]['bad'] and refs[j]['share']>=.5}
    if len(tones)==1 and p.get('share',0)>=.5 and p['color'] not in tones and '颜色不符' not in r['issues']:
        issue(r,'标准图色差',f"{p['path']} 主色估计为{p['color']}色，标准图为{next(iter(tones))}色。即使外形接近也请核对颜色。")

def compare(rows,pics,refs,features):
    free=[p for p in pics if not p['owners'] and not p['bad'] and features.get(p['digest']) is not None]
    free_features=np.array([features[p['digest']] for p in free]) if free else None
    for r in rows:
        if not r['refs']: issue(r,'缺标准图','标准图库中未找到同编码图片，无法核实款式。')
        valid=[i for i in r['refs'] if not refs[i]['bad']]
        if len(valid)<len(r['refs']): issue(r,'标准图待核','有标准图损坏或无法读取。')
        if not valid: continue
        r['checked'].append('标准图外观')
        for i in r['photos']:
            p=pics[i]
            match=best(r,p,refs,features)
            if match:
                r['comparisons'][str(i)]=match
                if r['focus'] is None and match['score']<.78: r['focus']=i
                assess(r,p,match)
                check_color(r,p,refs)
        if free and r['issues']:
            scores=np.stack([free_features@features[refs[j]['digest']] for j in valid]).max(axis=0)
            for k in np.argsort(-scores)[:3]:
                if scores[k]>=.72:
                    r['suggestions'].append(dict(id=free[k]['id'],score=round(min(1,float(scores[k])),4)))

def signature(im):
    # Collapse image detail to reject simple re-encodes without silently removing different views.
    tile=np.asarray(im.resize((28,28),Image.Resampling.BILINEAR),dtype=np.int16)
    return tile if tile.std()>12 else None

def near(r,pics,sketches):
    # Restrict comparisons to a single product. Exact duplicates are handled separately.
    seen={}
    for i in r['photos']:
        p=pics[i]
        desc=sketches.get(p['digest'])
        if desc is None or p['digest'] in seen: continue
        for d,(j,other) in seen.items():
            delta=np.abs(desc-other)
            if np.mean(delta)<3.5 and (delta>23).mean()<.025:
                issue(r,'疑似重图',f"{pics[j]['path']} 与 {p['path']} 构图和颜色极近，请确认是否为压缩或缩放副本。")
                if r['focus'] is None:r['focus']=i
                return
        seen[p['digest']]=(i,desc)
        if len(seen)>=100:
            issue(r,'多图待核','单款来图过多，近似图检查仅覆盖前 100 张可比图片，请逐张确认。')
            return

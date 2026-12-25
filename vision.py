"""All models are local. No dynamic downloads, network APIs or hidden SKU lookup."""
import json, re
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageOps, ImageFilter
import onnxruntime as ort

MODELS = Path(__file__).resolve().parent / "models"
LABELS = json.loads((MODELS/"labels.json").read_text(encoding="utf-8"))
VECTORS = np.load(MODELS/"categories.npy")
ALIASES = sorted(((s.casefold(),i) for i,row in enumerate(LABELS[:-1]) for s in row),key=lambda x:-len(x[0]))
NAMES = ["黑","灰","白","红","橙","黄","绿","蓝","紫","粉","棕"]
WORDS = ["黑 black", "灰 银 gray grey silver", "白 white ivory", "红 red", "橙 橘 orange", "黄 金 yellow gold",
         "绿 green", "蓝 blue navy", "紫 purple violet lavender", "粉 pink", "棕 褐 咖啡 驼 brown camel"]
PHONE = re.compile(r"iphone\s*[- ]?(\d{1,2})(?!\d)\s*(pro\s*max|plus|pro|mini|e(?![a-z]))?", re.I)
def colors(text, title=False):
    t=text.lower()
    return [NAMES[i] for i,words in enumerate(WORDS)
            if any((w+('色' if title else '') in t) if not w.isascii() else
                   re.search(r'\b'+w+r'\b', t) for w in words.split())]

def phone(text):
    m=PHONE.search(text)
    if not m: return ''
    suffix=(m[2] or '').replace(' ','').lower()
    return 'iPhone '+m[1]+{'':'','promax':' Pro Max','pro':' Pro','plus':' Plus','mini':' mini','e':'e'}[suffix]

def expected(name):
    text=re.sub(r'\s+','',name.casefold())
    return next((i for word,i in ALIASES if word in text), None)

def session(path):
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=4
    opts.inter_op_num_threads=1
    opts.add_session_config_entry('session.intra_op.allow_spinning','0')
    opts.log_severity_level=3
    return ort.InferenceSession(str(MODELS/path),sess_options=opts,providers=['CPUExecutionProvider'])

@lru_cache(maxsize=1)
def encoder():
    return session('vision_model_quantized.onnx')

def category(im):
    tile=ImageOps.pad(im,(224,224),Image.Resampling.BICUBIC,color='white')
    a=np.asarray(tile,dtype=np.float32)/255
    a=(a-np.float32([.48145466,.4578275,.40821073]))/np.float32([.26862954,.26130258,.27577711])
    v=encoder().run(None,{'pixel_values':a.transpose(2,0,1)[None]})[0][0]
    scores=VECTORS@(v/np.linalg.norm(v))
    i,j=np.argsort(-scores)[:2]
    return LABELS[i][0],round(float(scores[i]-scores[j]),4),round(float(scores[i]),4)

def dominant(im):
    # Discount a uniform outer background. Low foreground share or busy borders -> unknown.
    tile=im.resize((108,108),Image.Resampling.BILINEAR)
    rgb=np.asarray(tile,dtype='f')
    rim=np.vstack(
        [v.reshape(-1,3) for v in (rgb[:3],rgb[-3:],rgb[:,:3],rgb[:,-3:])])
    bg=np.median(rim,axis=0)
    if np.mean(np.max(abs(rim-bg),axis=1)<35)<.64: return '',0
    fg=np.max(abs(rgb-bg),axis=2)>27
    if np.mean(fg)<.045: return '',0
    hsv=np.asarray(tile.convert('HSV'),dtype='f')[fg]
    hue,sat,val=(hsv/np.float32([255/360,255,255])).T
    index=np.select([val<.215,sat<.135,(hue<14)|(hue>=346),hue<43,hue<69,hue<172,hue<253,hue<300],
        [0,np.where(val>.83,2,np.where(val<.34,0,1)),3,4,5,6,7,8],9)
    index[(index==4)&(val<.78)]=10
    index[((index==3)&(hue>340)&(sat<.52)&(val>.7))]=9
    w=np.where(sat>.15,1.24,1.)
    hist=np.bincount(index,weights=w,minlength=len(NAMES))
    k=hist.argmax()
    return NAMES[k],round(float(hist[k]/hist.sum()),2)

@lru_cache(maxsize=1)
def text_models():
    detector=session('ch_PP-OCRv4_det_infer.onnx')
    reader=session('ch_PP-OCRv4_rec_infer.onnx')
    vocab=['']+reader.get_modelmeta().custom_metadata_map['character'].splitlines()+[' ']
    return detector,reader,vocab

def blocks(mask):
    # Project the DB text map onto rows then split separated horizontal words.
    def runs(arr):
        return np.flatnonzero(np.diff(np.r_[False,arr,False])).reshape(-1,2)
    for y0,y1 in runs(mask.any(axis=1)):
        if y1-y0<3: continue
        for x0,x1 in runs(mask[y0:y1].any(axis=0)):
            if x1-x0>=5: yield list(map(int,(x0,y0,x1,y1)))

def read_label(im):
    det,rec,chars=text_models()
    scale=min(768/max(im.size),1.5)
    w,h=[max(32,round(v*scale/32)*32) for v in im.size]
    a=np.asarray(im.resize((w,h)),dtype='f')[:,:,::-1]/255
    a=(a-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
    p=det.run(None,{'x':a.transpose(2,0,1)[None]})[0][0,0]
    mask=np.asarray(Image.fromarray((p>.32).astype('uint8')).filter(ImageFilter.MaxFilter(5)))
    parts=[]
    for x0,y0,x1,y1 in sorted(blocks(mask),key=lambda b:(b[1],b[0]))[:30]:
        if p[y0:y1,x0:x1].max()<.68: continue
        pad=max(2,int((y1-y0)*.38))
        box=(max(x0-pad,0),max(y0-pad,0),min(w,x1+pad),min(h,y1+pad))
        tile=im.crop(tuple(round(n*r) for n,r in zip(box,[im.width/w,im.height/h]*2)))
        if not tile.height or not tile.width: continue
        width=max(12,min(960,round(tile.width*48/tile.height)))
        buf=np.zeros((48,max(width,320),3),dtype='f')
        buf[:,:width,:]=np.asarray(tile.resize((width,48)),dtype='f')[:,:,::-1]/127.5-1
        logits=rec.run(None,{'x':buf.transpose(2,0,1)[None]})[0][0]
        ids=np.argmax(logits,axis=1)
        keep=(ids!=0)&(ids!=np.r_[-1,ids[:-1]])
        if keep.any() and np.mean(logits.max(axis=1)[keep])>.72:
            parts.append(''.join(chars[k] for k in ids[keep]).strip())
    return ' '.join(parts)[:512]

def compare_model(spec,txt):
    key=lambda s:re.sub(r'[\s_.\-]','',s.casefold())
    p=phone(spec)
    if p:
        choices={phone(m[0]) for m in PHONE.finditer(txt)}
        if len(choices)==1 and key(p)==key(spec):
            got=choices.pop()
            return got,'' if got==p else '型号不符'
        return txt or '未读到型号','型号待核'
    found=bool(re.search(r'(?<![a-z0-9])'+re.escape(spec.casefold())+r'(?![a-z0-9])',txt.casefold()))
    return txt or '未读到型号','' if found and len(spec)>=3 else '型号待核'

if __name__=='__main__':
    import time
    for path in sorted(Path('assets').glob('item*.png')):
        im=Image.open(path).convert('RGB')
        t=time.perf_counter()
        print(path.name,dominant(im),category(im),round(time.perf_counter()-t,3),read_label(im) if '4' in path.name else '')

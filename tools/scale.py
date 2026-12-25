"""Load-only benchmark. Same nine photos, distinct file bytes. No accuracy extrapolation."""
from pathlib import Path
import csv,sys,time,tempfile,json
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from audit import run
from catalog import read_table
Path('.work').mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix="load-",dir=".work") as td:
    root=Path(td)
    pic=root/'imgs'
    pic.mkdir()
    names=['运动鞋','运动鞋','双肩包','手机壳','耳机','棒球帽','水杯','卫衣','单肩包']
    samples=[Path(f'assets/item{i+1}.png').read_bytes() for i in range(9)]
    with (root/'goods.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['商品编码','名称','适用型号'])
        for i in range(1000):
            sku=f'G-{i:05}'
            j=i%9
            w.writerow([sku,names[j],'iPhone 16' if j==3 else ''])
            for k in range(5):
                # Trailing metadata forces a cache miss for every input.
                tag=f'{sku}_{k:02}'
                (pic/(tag+'.png')).write_bytes(samples[j]+tag.encode())
    t=read_table(root/'goods.csv')
    st=time.monotonic()
    def log(i,n,s):
        if i%250==0: print(i,n,round(time.monotonic()-st,2),flush=True)
    res,_=run(t,pic,t['mapping'],True,log)
    assert len(res['rows'])==1000 and len(res['pics'])==5000
    assert all(len(r['photos'])==5 for r in res['rows'])
    assert all(not p['bad'] and p['category'] for p in res['pics'])
    assert all('型号不符' in r['issues'] for r in res['rows'] if r['model'])
    print('SUCCESS',res['elapsed'],flush=True)
    Path('.work/perf.json').write_text(json.dumps(dict(elapsed=res['elapsed'],rows=1000,images=5000,ocr=sum(p['read'] for p in res['pics']),dimension='418x418')))

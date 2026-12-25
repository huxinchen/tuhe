"""Parallel range resume for large model files on low-throughput connections."""
from extra_models import *
from concurrent.futures import ThreadPoolExecutor,as_completed
folder=Path('.work/vl-chunks')
folder.mkdir(parents=True,exist_ok=True)
def part(task):
    path,name,start,end=task
    dst=folder/(Path(name).stem+'-'+str(start))
    expected=end-start+1
    for n in range(8):
        try:
            off=dst.stat().st_size if dst.exists() else 0
            if off==expected:return dst
            host='huggingface.co' if n%3!=2 else 'hf-mirror.com'
            with requests.get('https://'+host+'/'+path+'?download=true',headers={'Range':f'bytes={start+off}-{end}'},timeout=(16,35),stream=True) as r:
                assert r.status_code==206 and r.headers['Content-Range'].startswith(f'bytes {start+off}-{end}/'),r.status_code
                with dst.open('ab') as w:
                    for ch in r.iter_content(262144):w.write(ch)
            if dst.stat().st_size==expected:return dst
        except Exception as e:
            if n>1:print('retry',n,name,start,str(e)[:60],flush=True)
            time.sleep(1)
    raise RuntimeError(task)
def assemble(item,length):
    path,name,expected=item
    dst=Path(name)
    if dst.exists():return
    piece=dst.with_suffix('.part')
    if not piece.exists():piece.touch()
    ranges=[(path,name,k,min(length,k+8*1024*1024)-1) for k in range(piece.stat().st_size,length,8*1024*1024)]
    with ThreadPoolExecutor(5) as pool:
        futures=[pool.submit(part,v) for v in ranges]
        for i,f in enumerate(as_completed(futures)):
            f.result()
            if i%6==0:print(name,i+1,len(ranges),flush=True)
    with piece.open('ab') as w:
        for f in futures:
            with f.result().open('rb') as r:shutil.copyfileobj(r,w)
    with piece.open('rb') as r:assert hashlib.file_digest(r,'sha256').hexdigest()==expected
    piece.rename(dst)
    print('verified',name,flush=True)
with ThreadPoolExecutor(2) as pool:
    list(pool.map(assemble,items[1:],[1107409952,445053216]))

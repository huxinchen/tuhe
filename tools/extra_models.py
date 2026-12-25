"""Offline release preparation only. Never invoked from the application."""
from pathlib import Path
import hashlib, requests, concurrent.futures, shutil, time
DINO='Xenova/dinov2-small/resolve/c2bb04a51fab207c420665f1946016107bffc701/'
VL='Qwen/Qwen3-VL-2B-Instruct-GGUF/resolve/52d6c8ffea26cc873ac5ad116f8631268d7eb503/'
items=[
 (DINO+'onnx/model_quantized.onnx','models/dinov2s.onnx','3afdc8bc63b50558d6e5770f5b799bb82455c2311183a2de43803f343a29d917'),
 (VL+'Qwen3VL-2B-Instruct-Q4_K_M.gguf','vision-plus/qwen-vl.gguf','089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae'),
 (VL+'mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf','vision-plus/mmproj.gguf','f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82')
]
def get(item):
    path,name,expected=item
    dst=Path(name)
    dst.parent.mkdir(exist_ok=True)
    if dst.is_file():
        with dst.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()==expected: return
        raise RuntimeError('different file already exists at '+name)
    tmp=dst.with_suffix('.part')
    for host in ['huggingface.co','huggingface.co','hf-mirror.com','huggingface.co']:
        try:
            offset=tmp.stat().st_size if tmp.exists() else 0
            headers={'Range':f'bytes={offset}-'} if offset else {}
            with requests.get('https://'+host+'/'+path,timeout=(15,75),stream=True,headers=headers) as r:
                print(name,r.status_code,r.headers.get('Content-Length'),offset,flush=True)
                if r.status_code==416: tmp.unlink(missing_ok=True)
                r.raise_for_status()
                with tmp.open('ab' if r.status_code==206 else 'wb') as f:
                    for chunk in r.iter_content(1024*1024): f.write(chunk)
            with tmp.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
                    tmp.unlink()
                    raise ValueError('hash mismatch')
            tmp.rename(dst)
            print(name,'verified',flush=True)
            return
        except Exception as exc:
            print(name,str(exc)[:140],flush=True)
            time.sleep(2)
    raise RuntimeError('Download failed '+name)
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(3) as pool: list(pool.map(get,items))

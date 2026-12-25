"""Build-time only. Runtime uses bundled images encoder & category vectors."""
import requests, pathlib, concurrent.futures, time, hashlib
rev = "6b7c523703ae26e39be4b03774966f8571c7f523"
def get(file):
    path=pathlib.Path("models" if file.startswith("vision") else ".work")/file
    if path.is_file(): return
    url = f"Xenova/clip-vit-base-patch32/resolve/{rev}/"+("onnx/" if file.endswith('.onnx') else "")+file
    for host in ["huggingface.co","hf-mirror.com","huggingface.co"]:
        try:
            with requests.get('https://'+host+'/'+url, stream=True, timeout=55) as r:
                r.raise_for_status()
                print(file, r.headers.get('Content-Length'), flush=True)
                with path.with_suffix('.part').open('wb') as f:
                    for chunk in r.iter_content(1024*512):
                        f.write(chunk)
                if file.endswith('.onnx'):
                    assert path.with_suffix('.part').stat().st_size>50000000
                path.with_suffix('.part').replace(path)
                print(file,hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)
                return
        except Exception as e:
            print(file, str(e)[:60],flush=True)
    raise RuntimeError(file)
list(concurrent.futures.ThreadPoolExecutor(4).map(get,['vision_model_quantized.onnx','text_model_quantized.onnx','tokenizer.json']))

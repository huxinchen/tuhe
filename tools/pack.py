"""Build self-contained releases from the public sample, with optional local vision."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from shutil import copyfile
import hashlib, sys
root=Path('交付')
app=root/'图核'
plus=app/'vision-plus'
def digest(f):
    with f.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

def pack(label,source,full=False):
    target=root/('图核_'+label+'.zip')
    temp=target.with_suffix('.building')
    entries=sorted(f for f in source.rglob('*') if f.is_file() and (full or not f.is_relative_to(plus)))
    with ZipFile(temp,'w',compression=ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for f in entries:
            if f.is_symlink() or f.name.startswith('~$') or f.suffix in {'.part','.tmp','.log'}:raise ValueError(f)
            z.write(f,f.relative_to(root).as_posix(),compress_type=ZIP_STORED if f.suffix=='.gguf' else ZIP_DEFLATED)
    with ZipFile(temp) as z:
        names=set(z.namelist())
        assert len(names)==len(entries)
        assert z.testzip() is None
        for f in entries:
            assert z.getinfo(f.relative_to(root).as_posix()).file_size==f.stat().st_size
        if source==app:
            for fn in ['Tuhe.exe','demo/夏季上新.xlsx','使用说明.txt','_internal/models/vision_model_quantized.onnx',
                       '_internal/static/index.html','_internal/static/review.js','_internal/models/dinov2s.onnx',
                       'demo/标准图/SH-1024.png','licenses/DINOv2.txt','licenses/模型来源.md']:
                assert '图核/'+fn in names,fn
            assert any('/vision-plus/' in f for f in names)==full
            if full:
                for fn in ['bin/llama-server.exe','bin/mtmd.dll','mmproj.gguf','qwen-vl.gguf']:
                    assert '图核/vision-plus/'+fn in names,fn
    temp.replace(target)
    print(target,len(entries),target.stat().st_size,digest(target),flush=True)

if __name__=='__main__':
    kind=sys.argv[1] if len(sys.argv)>1 else 'app'
    if kind in ('app','all'):
        copyfile('models/来源.md',app/'licenses'/'模型来源.md')
        copyfile('使用说明.txt',app/'使用说明.txt')
        for f in Path('static').iterdir():
            if f.is_file():assert digest(f)==digest(app/'_internal'/f),f
        assert digest(app/'_internal'/'models'/'dinov2s.onnx')=='3afdc8bc63b50558d6e5770f5b799bb82455c2311183a2de43803f343a29d917'
        pack('Windows便携版',app)
        if plus.exists():
            assert digest(plus/'qwen-vl.gguf')=='089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae'
            assert digest(plus/'mmproj.gguf')=='f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82'
            pack('Windows增强版_含AI细看',app,True)
    if kind in ('promo','all'):
        pack('宣传素材',root/'宣传素材')

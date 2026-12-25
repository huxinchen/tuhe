from pathlib import Path
import requests,shutil,concurrent.futures
out=Path('licenses')
out.mkdir(exist_ok=True)
p=Path('.venv/Lib/site-packages')
for folder in p.glob('*.dist-info'):
    if folder.name.lower().startswith(('pip-','pyinstaller','setuptools','pefile','pywin','altgraph','humanfriendly','sympy','mpmath','pyreadline','coloredlogs','flatbuffers')):continue
    for f in folder.rglob('*'):
        if f.is_file() and f.name.lower().startswith(('license','licence','notice','copying','authors')):shutil.copy(f,out/(folder.name.split('.dist')[0]+'_'+f.name+'.txt'))
for f in ['LICENSE','ThirdPartyNotices.txt']:shutil.copy(p/'onnxruntime'/f,out/('onnxruntime_'+f+'.txt'))
import sys
shutil.copy(Path(sys.base_prefix)/'LICENSE.txt',out/'Python.txt')
def download(v):
    k,u=v
    r=requests.get('https://raw.githubusercontent.com/'+u,timeout=24)
    print(k,r.status_code,len(r.content))
    if r.ok: (out/(k+'.txt')).write_bytes(r.content)
with concurrent.futures.ThreadPoolExecutor(6) as ex:
    list(ex.map(download,{'CLIP':'openai/CLIP/main/LICENSE','RapidOCR':'RapidAI/RapidOCR/main/LICENSE','PaddleOCR':'PaddlePaddle/PaddleOCR/main/LICENSE','Tk':'tcltk/tk/core-8-6-branch/license.terms','Tcl':'tcltk/tcl/core-8-6-branch/license.terms'}.items()))

"""Repackage a UI-only update using verified upstream Windows executables and models."""
from pathlib import Path
import hashlib
import shutil
import zipfile
import subprocess

base = Path('original')
out = Path('release')
out.mkdir(exist_ok=True)
pins = {
    'Tuhe-2.0.0-Windows-x64.zip': 'b1f3281e733ea55e689fa5ba11678c63755edc24d8dfedb42ffc05822e2afc48',
    'Tuhe-2.0.0-Windows-x64-Plus.zip': 'c26452b4e896c9236986cca73b44947389ddc62dd4f96b7daf4294ec354d1a0d',
}
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

# Prevent accidental publication of a stale binary if Python code has changed.
subprocess.run(['git','diff','--exit-code','v2.0.0','HEAD','--','*.py',':(exclude)tools/**',':(exclude)test_*.py','requirements.txt'],check=True)
changes = {'图核/_internal/static/'+name:Path('static',name) for name in ('forms.js','v2.css','index.html')}
changes['图核/使用说明.txt'] = Path('使用说明.txt')
license_file = base/'LICENSE.txt'
if digest(license_file)!='29cd73713c005f0963d5dabdc35e64305ec04a10af3b842863e5816abbb10a3a':
    raise ValueError('License differs')
shutil.copyfile(license_file, out/'LICENSE.txt')
sums=[]
for name, pin in pins.items():
    src=base/name
    if digest(src)!=pin:
        raise ValueError(name)
    target=out/name.replace('2.0.0','2.0.1')
    # Preserve all other file contents and compression methods.
    with zipfile.ZipFile(src) as original, zipfile.ZipFile(target,'w',compresslevel=5) as archive:
        names=original.namelist()
        assert len(set(names))==len(names) and set(changes)<=set(names)
        assert '图核/Tuhe.exe' in names
        for item in original.infolist():
            if item.filename in changes:
                archive.writestr(item,changes[item.filename].read_bytes())
            else:
                with original.open(item) as source, archive.open(item,'w') as dest:
                    shutil.copyfileobj(source,dest,1024*1024)
    with zipfile.ZipFile(target) as result:
        assert result.namelist()==names and result.testzip() is None
        for key,path in changes.items():
            assert result.read(key)==path.read_bytes()
    sums.append(digest(target)+'  '+target.name)
    print(sums[-1],flush=True)
(out/'SHA256SUMS.txt').write_text('\n'.join(sums)+'\n',encoding='ascii')

"""Local Windows launcher and capability-scoped loopback service."""
import argparse, hashlib, os, json, secrets, sys, time, threading, queue, webbrowser, traceback
from pathlib import Path
from concurrent.futures import Future
from flask import Flask, request, send_from_directory, abort, jsonify, Response
from waitress import create_server
import audit, catalog, deliver, review, vl

ROOT=Path(__file__).resolve().parent
HOME=Path(sys.executable).parent if getattr(sys,'frozen',False) else ROOT
DEMO=HOME/'demo'
PLUS=HOME/'vision-plus'
TOKEN=secrets.token_urlsafe(24)
BASE='/'+TOKEN+'/'
app=Flask('Tuhe',static_folder=None)
app.config.update(MAX_CONTENT_LENGTH=1024**2)
lock=threading.RLock()
dialogs=queue.SimpleQueue()
stop=threading.Event()
state=dict(job='idle',done=0,total=0,label='',error='',export=None,revision='',demo=True)
active={}
draft={}
data_dir=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Tuhe'
default_out=Path.home()/'Documents'/'图核导出'
host=''

@app.before_request
def restrict():
    if host and request.host!=host: abort(403)
    if request.method=='POST' and (request.headers.get('X-Tuhe')!='1' or
        (request.headers.get('Origin') and request.headers['Origin']!='http://'+host)): abort(403)

@app.after_request
def headers(resp):
    resp.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
        'Content-Security-Policy':"default-src 'self'; img-src 'self' data:; object-src 'none'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"})
    return resp

@app.get(BASE)
def homepage(): return send_from_directory(ROOT/'static','index.html')

@app.get(BASE+'static/<path:filename>')
def resources(filename): return send_from_directory(ROOT/'static',filename)

@app.get(BASE+'demo.xlsx')
def sample(): return send_from_directory(DEMO,'夏季上新.xlsx',as_attachment=True,download_name='商品表示例.xlsx')

def public_error(e):
    if isinstance(e,PermissionError): return '没有读写权限或文件被占用，请关闭文件后重试。'
    if isinstance(e,FileNotFoundError): return '找不到文件，请检查所选目录和文件是否还在。'
    if isinstance(e,UnicodeError): return '无法读取表格编码，请另存为 UTF-8 CSV 或 XLSX。'
    if isinstance(e,ValueError): return str(e)[:300]
    if isinstance(e,IndexError): return '找不到所选工作表或列。'
    if isinstance(e,OSError): return '文件读写失败，请检查磁盘剩余空间、权限和路径长度。'+str(e)[:100]
    return '处理失败，请检查输入文件是否损坏、加密或被占用。'+type(e).__name__

def choose(typ):
    pending=Future()
    dialogs.put((typ,pending))
    return pending.result()

def table_preview(path,sheet=0,header=0):
    t=catalog.read_table(path,sheet,header)
    schema=hashlib.sha256(json.dumps(t['headers'],ensure_ascii=False).encode()).hexdigest()
    saved=data_dir/('columns-'+schema+'.json')
    if saved.exists() and path.parent.resolve()!=DEMO.resolve():
        try:
            mapping=json.loads(saved.read_text(encoding='utf8'))
            if set(mapping)==set(catalog.FIELDS) and all(type(i)==int and -1<=i<len(t['headers']) for i in mapping.values()):
                t['mapping']=mapping
        except (OSError,ValueError,TypeError): pass
    draft['settings']=saved
    draft.update(path=path,table=t)
    return {k:v for k,v in t.items() if k not in ('rows','digest','source')}

def get_folder(path):
    files=catalog.walk(path)
    draft.update(folder=path,files=files)
    return dict(name=path.name,count=len(files),examples=files[:3])

def tick(current,total,file):
    if stop.is_set(): raise ValueError('已取消本次核对。')
    state.update(done=current,total=total,label=file)

def persist():
    if state['demo']: return
    file=active['save']
    data=active['batch']['log']
    data_dir.mkdir(parents=True,exist_ok=True)
    tmp=file.with_suffix('.'+TOKEN+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    tmp.replace(file)

def scan(t,folder,mapping,ai,demo,files,standard=None,policy='strict'):
    folder=Path(folder).resolve()
    if t.get('source') and catalog.fingerprint(t['source'])!=t['digest']:
        raise ValueError('表格在预览后发生了变化，请重新选择商品表。')
    vectors={}
    batch,thumbs=audit.run(t,folder,mapping,ai,tick,files,standard=standard,policy=policy,features=vectors)
    restored=0
    save=None
    if not demo:
        key=[2,str(folder),str(standard),policy,t.get('source'),t.get('digest'),t['header'],batch['sheet'],ai,mapping,
             [(p['path'],p['digest'],p['bad']) for p in batch['pics']+batch['refs']]]
        sig=hashlib.sha256(json.dumps(key,sort_keys=True).encode()).hexdigest()
        save=data_dir/(sig+'.json')
        if save.exists():
            try:
                actions=json.loads(save.read_text(encoding='utf8'))
                restored=review.restore(batch,actions)
            except Exception:
                review.setup(batch,policy)
                batch['restoreError']=True
                restored=0
    batch.update(revision=secrets.token_hex(6),demo=demo,restored=restored,plus=vl.installed(PLUS))
    with lock:
        active.update(batch=batch,thumbs=thumbs,folder=folder,save=save,standard=standard,vectors=vectors,
                      tableFile=t.get('source'),tableDigest=t.get('digest'),observations={})
        state.update(revision=batch['revision'],demo=demo,export=None)
        draft.clear()

def run_demo():
    t=catalog.read_table(DEMO/'夏季上新.xlsx')
    scan(t,DEMO/'供应商来图',t['mapping'],True,True,None,DEMO/'标准图')

def unchanged():
    b=active['batch']
    try:
        if active['tableFile'] and catalog.fingerprint(active['tableFile'])!=active['tableDigest']:
            raise ValueError('商品表发生变化')
        for k,files in [('folder',b['pics']),('standard',b['refs'])]:
            parent=active[k]
            if not parent:continue
            if catalog.walk(parent)!=[p['path'] for p in files]:raise ValueError('图片目录发生变化')
            for i,p in enumerate(files):
                if i%50==0:tick(i,len(files),'核验文件 '+p['path'])
                if p['digest'] and catalog.fingerprint(parent/p['path'])!=p['digest']:
                    raise ValueError('图片内容已变化 '+p['path'])
    except (OSError,ValueError) as e:
        b['stale']=True
        review.refresh(b)
        raise ValueError('本批审核已失效，请重新导入。'+str(e)) from e

def output(mode,only_report=False):
    dest=active.get('dest',default_out)
    if active['standard'] and Path(dest).resolve().is_relative_to(active['standard']):
        raise ValueError('请将结果保存到标准图库以外。')
    unchanged()
    result=deliver.export(active['batch'],active['thumbs'],active['folder'],dest,mode,tick,only_report=only_report)
    with lock: state.update(export=result)

def work(job,fn,*args):
    stop.clear()
    state.update(job=job,done=0,total=0,label='正在准备',error='')
    def target():
        try: fn(*args)
        except Exception as exc:
            if sys.stderr and not isinstance(exc,ValueError): traceback.print_exc()
            state.update(error=public_error(exc))
        finally: state.update(job='idle')
    threading.Thread(target=target,daemon=True).start()

@app.get(BASE+'picture/<revision>/<int:i>/<size>',defaults={'isref':False})
@app.get(BASE+'reference/<revision>/<int:i>/<size>',defaults={'isref':True})
def picture(revision,i,size,isref):
    with lock:
        if revision!=state['revision']: abort(404)
        files=active['batch']['refs' if isref else 'pics']
        if i>=len(files):abort(404)
        p=files[i]
        if p['bad']: abort(404)
        folder=active['standard' if isref else 'folder']
        image=active['thumbs'][p['digest']]
    if size=='view':
        try: image=audit.jpeg(audit.load_pic(audit.source_bytes(folder,p))[0],1280)
        except Exception: abort(409)
    return Response(image,mimetype='image/jpeg')

@app.get(BASE+'api/status')
def status():
    with lock: return jsonify(**state,out=str(active.get('dest',default_out)))
@app.get(BASE+'api/result')
def result():
    with lock: return jsonify(active.get('batch'))

def require_revision(a):
    b=active.get('batch')
    if not b or a.get('revision')!=state['revision'] or a.get('version')!=b['version']:
        raise ValueError('其他页面已更新本批记录，请刷新页面再操作。')
    if b.get('stale'):raise ValueError('本批审核已失效，请重新导入。')
    return b

def second_opinion(a):
    with lock:
        b=require_revision(a)
        r=b['rows'][int(a['id'])]
        i=int(a['photo'])
        if i not in r['photos']+r['selected']:raise ValueError('请选择当前商品的图片。')
        p=b['pics'][i]
        ref_id=r['comparisons'].get(str(i),{}).get('ref')
        key=(i,ref_id)
        cache=active['observations']
        def snapshot(folder,pic):
            im,_=audit.load_pic(audit.source_bytes(folder,pic))
            return audit.jpeg(im,600)
        image=snapshot(active['folder'],p)
        reference=snapshot(active['standard'],b['refs'][ref_id]) if ref_id is not None else None
    if key not in cache:cache[key]=vl.describe(PLUS,image,reference)
    return dict(observation=cache[key])

@app.post(BASE+'api/<cmd>')
def api(cmd):
    a=request.get_json()
    try:
        if cmd=='describe':return second_opinion(a)
        with lock:
            if state['job']!='idle':
                if cmd=='cancel' and state['job']=='scan':
                    stop.set()
                    return {}
                raise ValueError('上一项操作还未完成。')
            if cmd=='demo': work('scan',run_demo)
            elif cmd=='example':
                draft['standard']=DEMO/'标准图'
                return dict(t=table_preview(DEMO/'夏季上新.xlsx'),f=get_folder(DEMO/'供应商来图'),
                            ref={'name':'标准图','count':len(catalog.walk(draft['standard']))})
            elif cmd=='standard':
                path=choose('standard')
                if not path:return dict(cancelled=True)
                files=catalog.walk(path)
                if not files:raise ValueError('该目录没有可用标准图。')
                draft['standard']=Path(path).resolve()
                return dict(name=Path(path).name,count=len(files))
            elif cmd=='table':
                path=choose('table')
                if path: return table_preview(Path(path))
                return dict(cancelled=True)
            elif cmd=='preview':
                return table_preview(draft['path'],int(a['sheet']),int(a['header']))
            elif cmd=='folder':
                path=choose('folder')
                if path: return get_folder(Path(path))
                return dict(cancelled=True)
            elif cmd=='dest':
                path=choose('dest')
                if path: active['dest']=Path(path)
                return dict(out=str(active.get('dest',default_out)))
            elif cmd=='scan':
                if not {'path','folder','table'}<=draft.keys(): raise ValueError('请先选表格和图片文件夹。')
                t=draft['table']
                m={k:int(a['mapping'].get(k,-1)) for k in catalog.FIELDS}
                catalog.records(t,m)
                std=draft.get('standard') if a.get('standard') else None
                if a.get('standard') and not std:raise ValueError('请重新选择标准图库。')
                policy=a.get('policy','strict')
                if policy not in review.POLICIES:raise ValueError('请选择审核模式。')
                is_demo=draft['path'].parent.resolve()==DEMO.resolve() and draft['folder'].resolve()==(DEMO/'供应商来图').resolve()
                if not is_demo:
                    data_dir.mkdir(parents=True,exist_ok=True)
                    draft['settings'].write_text(json.dumps(m),encoding='utf8')
                work('scan',scan,t,draft['folder'],m,bool(a['ai']),is_demo,None,std,policy)
            elif cmd=='reveal':
                if not state['export']: raise ValueError('请先导出。')
                os.startfile(state['export']['folder'])
            elif cmd in ('review','verify','export'):
                b=require_revision(a)
                if cmd!='export':
                    rid=a['id']
                    if type(rid)!=int or not 0<=rid<len(b['rows']):raise ValueError('无效商品。')
                    r=b['rows'][rid]
                    ids=a.get('selected',[])
                    op=a.get('action')
                    if op=='final':ids=r['selected'].copy()
                    warnings=[]
                    if op in ('keep','final') or cmd=='verify':
                        warnings=audit.evidence(b,r,ids,active['folder'],active['vectors'])
                    if cmd=='verify':
                        return dict(warnings=warnings,comparisons=r['comparisons'],ocr={str(i):b['pics'][i]['ocr'] for i in ids})
                    if warnings and not str(a.get('memo','')).strip() and op!='final':
                        raise ValueError('仍有未解决的提示，请填写人工核实依据。')
                    row=review.act(b,rid,op,ids,str(a.get('memo','')),a.get('actor',''),warnings)
                    try: persist()
                    except Exception:
                        before=b['log'][:-1]
                        review.setup(b,b['policy'])
                        review.restore(b,before)
                        raise
                    state['export']=None
                    return dict(row=row,event=b['log'][-1],version=b['version'],summary=b['summary'])
                state['export']=None
                only=bool(a.get('onlyReport'))
                if not only and (b['summary']['blocked'] or not b['summary']['passed']):
                    raise ValueError('暂不可放行，请先完成审核或只导出报告。')
                work('export',output,a.get('mode','sku'),only)
            else: abort(404)
        return {}
    except Exception as e:
        if sys.stderr and not isinstance(e,ValueError): traceback.print_exc()
        return jsonify(error=public_error(e)),400

def launcher(url):
    import tkinter as tk
    from tkinter import filedialog,messagebox
    root=tk.Tk()
    root.title('图核 · 商品图核对')
    if (ROOT/'static'/'logo.ico').exists(): root.iconbitmap(str(ROOT/'static'/'logo.ico'))
    root.geometry('430x218')
    root.configure(bg='#f5f7fc')
    root.resizable(False,False)
    tk.Label(root,text='图核    本地服务运行中',font=('Microsoft YaHei UI',15,'bold'),bg='#f5f7fc',fg='#17263c').pack(pady=(22,6))
    tk.Label(root,text='使用时请保留这个窗口，关闭窗口即可退出。',font=('Microsoft YaHei UI',10),bg='#f5f7fc',fg='#596782').pack()
    tk.Button(root,text='打开核对工作台',font=('Microsoft YaHei UI',11,'bold'),bg='#3158eb',fg='white',relief='flat',width=22,pady=7,command=lambda:webbrowser.open(url)).pack(pady=17)
    tk.Label(root,text=url,font=('Consolas',9),bg='#f5f7fc',fg='#576887').pack()
    def poll():
        if not dialogs.empty():
            typ,f=dialogs.get()
            try:
                root.deiconify()
                root.attributes('-topmost',True)
                root.lift()
                if typ=='table':
                    path=filedialog.askopenfilename(parent=root,title='选择商品表',filetypes=[('商品表','*.xlsx *.xls *.xlsm *.csv *.tsv')])
                else: path=filedialog.askdirectory(parent=root,title={'dest':'选择导出位置','standard':'选择独立标准图库'}.get(typ,'选择供应商图片文件夹'),mustexist=True)
                f.set_result(path)
            except Exception as e: f.set_exception(e)
            finally:
                root.attributes('-topmost',False)
                root.iconify()
        root.after(100,poll)
    def close():
        if state['job']=='idle' or messagebox.askyesno('退出图核','仍在处理文件。退出将中断当前任务，确定退出吗？',parent=root):
            root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    root.after(400,lambda:webbrowser.open(url))
    root.after(1800,root.iconify)
    poll()
    root.mainloop()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--headless',action='store_true')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--table',type=Path)
    parser.add_argument('--standard',type=Path)
    parser.add_argument('--policy',choices=list(review.POLICIES),default='strict')
    parser.add_argument('--images',type=Path)
    parser.add_argument('--url-file',type=Path)
    args=parser.parse_args()
    if args.out: default_out=args.out.resolve()
    server=create_server(app,host='127.0.0.1',port=0,threads=6)
    host=f'127.0.0.1:{server.effective_port}'
    url=f'http://{host}'+BASE
    if args.table and args.images:
        t=catalog.read_table(args.table)
        work('scan',scan,t,args.images.resolve(),t['mapping'],True,False,None,args.standard.resolve() if args.standard else None,args.policy)
    else: work('scan',run_demo)
    if args.url_file:
        with args.url_file.open('x',encoding='utf8') as f: f.write(url)
    if sys.stdout: print(url,flush=True)
    if args.headless: server.run()
    else:
        threading.Thread(target=server.run,daemon=True).start()
        try:launcher(url)
        finally:vl.stop()
        os._exit(0)

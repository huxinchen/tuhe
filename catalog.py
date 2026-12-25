"""Read user-selected sheets and index local files. No supplier path is a destination."""
import csv, io, re, os, unicodedata, zipfile
import hashlib
from pathlib import Path
from collections import defaultdict
from openpyxl import load_workbook
from vision import colors,phone
EXTS={'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff','.avif','.jfif','.gif'}
FIELDS={
    "sku":"商品编码 sku 商家编码 商家货号 编码 货号 款号 产品编号 产品编码 商品编号 商品货号 商品sku skuid skucode seller-sku sellersku itemnumber code 编号 产品货号 货品编码",
    "name":"商品名称 商品标题 商品信息 商品名 产品名称 名称 产品名 标题 品名 title name productname item product titlecn",
    "color":"颜色 颜色分类 色系 色号 颜色名称 color colour option1value",
    "model":"适用型号 商品型号 产品型号 型号 适配机型 机型 model compatiblemodel",
    "file":"指定图片 文件名 图片名称 图片文件名 图片名 图片路径 主图文件名 图片 主图 主图名称 image images imagefile filename imagepath imagename picture",
    "qty":"应有图数 应有图片数 应有图片数量 应交张数 应交图数 要求图数 图片数量 所需图片数 计划图数 expectedimages imagecount requiredimages"
}
def key(s):
    return unicodedata.normalize('NFKC',s).strip().replace('\\','/').casefold()

def field(s):
    return re.sub(r'[\s_（）()\-]','',key(s))

def infer(headers):
    names=[field(v) for v in headers]
    return {k:next((names.index(field(word)) for word in words.split() if field(word) in names),-1)
            for k,words in FIELDS.items()}

def as_text(v,fmt=''):
    if v is None: return ''
    if isinstance(v,float) and v.is_integer(): v=int(v)
    if isinstance(v,int) and re.fullmatch('0{2,40}',fmt or ''): return str(v).zfill(len(fmt))
    return str(v).strip()

def fingerprint(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read_table(path,sheet=0,header=0):
    path=Path(path)
    ext=path.suffix.lower()
    if path.stat().st_size>100*1024**2: raise ValueError("表格超过 100 MB，请拆分商品表或移除内嵌大图。")
    digest=fingerprint(path)
    names=[path.stem]
    rows=[]
    def consume(it):
        for n,row in enumerate(it,1):
            if len(row)>512 or n>60000: raise ValueError('数据过大，请保留前 512 列、6 万行以内的有效内容。')
            if any(row): rows.append((n,list(row)))
    if ext in ('.xlsx','.xlsm'):
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist())>700*1024**2: raise ValueError("表格解压后过大，请先精简。")
        book=load_workbook(path,read_only=True,data_only=True,keep_links=False)
        try:
            names=[ws.title for ws in book.worksheets]
            ws=book.worksheets[sheet]
            if (ws.max_column or 0)>512 or (ws.max_row or 0)>60000: raise ValueError('请先去除远处的空白格式，保留 512 列、6 万行以内的数据。')
            consume(([as_text(c.value,c.number_format) for c in row] for row in ws.iter_rows()))
        finally: book.close()
    elif ext=='.xls':
        import xlrd
        b=xlrd.open_workbook(str(path),formatting_info=True)
        names=b.sheet_names()
        ws=b.sheet_by_index(sheet)
        def fmt(n,c):
            idx=b.xf_list[ws.cell_xf_index(n,c)].format_key
            return getattr(b.format_map.get(idx),'format_str','')
        consume(([as_text(v,fmt(n,c)) for c,v in enumerate(ws.row_values(n))] for n in range(ws.nrows)))
    elif ext in ('.csv','.tsv'):
        data=path.read_bytes()
        try: raw=data.decode('utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
        except UnicodeError: raw=data.decode('gb18030')
        try: sep=csv.Sniffer().sniff(raw[:4096],delimiters='\t,;').delimiter
        except csv.Error: sep='\t' if ext=='.tsv' else ','
        consume(([s.strip() for s in row] for row in csv.reader(io.StringIO(raw),delimiter=sep)))
    else: raise ValueError('请选择 XLSX、XLS、XLSM、CSV 或 TSV 文件。')
    if not rows:
        if len(names)>1:
            return dict(name=path.name,sheet=sheet,sheets=names,header=1,headers=[],mapping=infer([]),
                        count=0,preview=[],rows=[])
        raise ValueError('工作表为空，请选择有数据的表。')
    if header:
        ix=next((i for i,(n,_) in enumerate(rows) if n==header),None)
        if ix is None: raise ValueError('该行为空，请检查表头行号。')
    else:
        def score(i):
            m=infer(rows[i][1])
            return (m['sku']>=0)*6+sum(j>=0 for j in m.values())
        ix=max(range(min(15,len(rows))),key=score)
    n,h=rows[ix]
    h=[v or f'第 {i+1} 列' for i,v in enumerate(h)]
    data=rows[ix+1:]
    if fingerprint(path)!=digest: raise ValueError('表格读取时被修改，请重新导入。')
    return dict(name=path.name,source=str(path.resolve()),digest=digest,sheet=sheet,sheets=names,header=n,headers=h,mapping=infer(h),count=len(data),
                preview=data[:5],rows=data)

def records(table,mapping):
    indices=[i for i in mapping.values() if i!=-1]
    by_name=mapping.get('sku',-1)<0
    if (by_name and mapping.get('name',-1)<0) or any(i<0 or i>=len(table['headers']) for i in indices):
        raise ValueError('请选择商品编码列。没有编码时，请选择商品名称列。')
    if len(set(indices))!=len(indices): raise ValueError('同一列不能用于两个字段。')
    result=[]
    for n,values in table['rows']:
        r={k:values[i] if 0<=(i:=mapping.get(k,-1))<len(values) else '' for k in FIELDS}
        if not any(r.values()): continue
        if by_name: r['sku']=r['name']
        if not r['color']:
            cs=colors(r['name'],True)
            if cs: r['color']='/'.join(x+'色' for x in cs)
            else:
                m=re.search(r'([红蓝黑白紫绿黄橙灰粉棕])(?=运动鞋|背包|衬衫|上衣|鞋|外套)',r['name'])
                if m: r['color']=m[1]+'色'
        if not r['model']: r['model']=phone(r['name'])
        r.update(id=len(result),line=n,photos=[],issues=[],notes=[],match='',decision='',selected=[],memo='')
        if r['qty'] and not re.fullmatch(r'[1-9][0-9]{0,4}',r['qty']):
            issue(r,'图数待核','应有图数应为正整数，请核实源表。')
            r['need']=0
        else: r['need']=int(r['qty'] or 0)
        result.append(r)
    if not result: raise ValueError('表头下方没有可读取的商品。请检查工作表、行号和列名。')
    return result

def walk(folder):
    folder=Path(folder).resolve()
    def failed(e): raise ValueError('无法读取目录，请检查访问权限。'+str(e))
    files=[]
    for root,dirs,names in os.walk(folder,onerror=failed):
        dirs[:]=[d for d in dirs if not (Path(root)/d).is_symlink() and not os.path.isjunction(Path(root)/d)
                 and not d.startswith('图核结果_')]
        for name in names:
            p=Path(root)/name
            if p.suffix.lower() in EXTS and not p.is_symlink():
                files.append(p.relative_to(folder).as_posix())
    return sorted(files,key=lambda s:(key(s),s))

def issue(row,kind,reason):
    if kind not in row['issues']: row['issues'].append(kind)
    if reason not in row['notes']: row['notes'].append(reason)

def bind(rows,files):
    exact,base,skus=defaultdict(list),defaultdict(list),defaultdict(list)
    pics=[]
    for i,f in enumerate(files):
        p=Path(f)
        exact[key(f)].append(i)
        base[key(p.name)].append(i)
        pics.append(dict(id=i,path=f,owners=[],bad='',digest='',color='',share=0,category='',ocr='',size='',dup=''))
    def attach(row,i,via):
        if i in row['photos']: return
        row['photos'].append(i)
        pics[i]['owners'].append(row['id'])
        row['match']=via
    for r in rows:
        sku=key(r['sku'])
        if not sku: issue(r,'缺编码','商品编码为空，请核对源表。')
        else: skus[sku].append(r)
        if r['file']:
            for f in re.split(r'[;；,，|\r\n]+',r['file']):
                f=key(f).removeprefix('./')
                if not f: continue
                hits=(exact if '/' in f else base).get(f,[])
                if not hits: issue(r,'缺图','未找到指定文件 '+f)
                elif len(hits)>1: issue(r,'同名冲突','不同目录存在同名图片 '+f+'，请指定相对路径。')
                for i in hits: attach(r,i,'指定文件')
    for sku,group in skus.items():
        if len(group)>1:
            for r in group: issue(r,'编码重复','相同编码出现在源表第 '+'、'.join(str(v['line']) for v in group[:10])+' 行，请核对变体。')
    for i,p in enumerate(pics):
        if p['owners']: continue
        path=Path(p['path'])
        stem=key(path.stem)
        # Longest complete SKU token wins, so AB and AB-01 cannot both win AB-01_02.
        candidates=[stem]+[stem[:m.start()] for m in reversed(list(re.finditer(r'[-_ .(（\[\]#【】]',stem)))]
        by_name=next((k for k in candidates if k in skus),None)
        by_dir=next((key(v) for v in reversed(path.parts[:-1]) if key(v) in skus),None)
        for sku in dict.fromkeys((by_name,by_dir)):
            for r in skus.get(sku,[]):
                if r['file']: continue
                attach(r,i,'编码前缀' if sku==by_name else '编码目录')
                if by_name and by_dir and by_name!=by_dir: issue(r,'关联冲突','文件名和目录分别对应不同编码。')
    for p in pics:
        if len(p['owners'])>1:
            for idx in p['owners']: issue(rows[idx],'关联冲突',p['path']+' 对应多行商品，请确认归属。')
    for r in rows:
        if not r['photos']: issue(r,'缺图','未匹配到商品图片，请检查编码、路径或补图。')
        seen=set()
        for i in r['photos']:
            f=key(Path(files[i]).name)
            if f in seen: issue(r,'同名冲突','不同目录存在同名图片 '+f)
            seen.add(f)
    return pics

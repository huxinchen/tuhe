"""Export checked copies and reports. Every run gets a distinct new subdirectory."""
from pathlib import Path
from datetime import datetime
from html import escape
import base64,re,zipfile,os
from audit import approved,source_bytes,state
import review
STAT={'clear':'抽检批次通过','pending':'待复核','keep':'已确认','hold':'待补换','first':'待终审'}
def safe(s):
    s=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',s).strip(' .')[:72].strip(' .') or '未填'
    if re.match(r'^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)',s,re.I): s='_'+s
    return s

def cell(v):
    return escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]','',str(v))[:32767])
def write_book(path,data):
    # Encode ALL supplier fields as literal inline strings. Excel never evaluates them as formula input.
    main='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    head='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    def relations(parts):
        return head+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(
            f'<Relationship Id="rId{i}" Type="{rel}/{kind}" Target="{url}"/>' for i,(kind,url) in enumerate(parts,1))+'</Relationships>'
    def override(name,kind):
        return f'<Override PartName="/xl/{name}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.{kind}+xml"/>'
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
        tabs,parts='',[]
        content=override('workbook','sheet.main')+override('styles','styles')
        for index,(title,widths,rows) in enumerate(data,1):
            tabs+=f'<sheet name="{title}" sheetId="{index}" r:id="rId{index}"/>'
            name=f'worksheets/sheet{index}'
            parts.append(('worksheet',name+'.xml'))
            content+=override(name,'worksheet')
            cols=''.join(f'<col min="{n}" max="{n}" width="{w}" customWidth="1"/>' for n,w in enumerate(widths,1))
            xml=[head,f'<worksheet xmlns="{main}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>']
            for rn,vals in enumerate(rows,1):
                height=26 if rn==1 else min(180,22*max((1+(len(str(v).encode("utf8"))*0.72)//w for v,w in zip(vals,widths)),default=1))
                xml.append(f'<row r="{rn}" ht="{height}" customHeight="1">')
                for ci,v in enumerate(vals):
                    adr=f'{chr(65+ci)}{rn}'
                    style=1 if rn==1 else 0
                    if type(v)==int: xml.append(f'<c r="{adr}"><v>{v}</v></c>')
                    else: xml.append(f'<c r="{adr}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{cell(v)}</t></is></c>')
                xml.append('</row>')
            xml.append(f'</sheetData><autoFilter ref="A1:{chr(64+len(widths))}{len(rows)}"/></worksheet>')
            z.writestr('xl/'+name+'.xml',''.join(xml))
        z.writestr('_rels/.rels',relations([('officeDocument','xl/workbook.xml')]))
        z.writestr('xl/_rels/workbook.xml.rels',relations(parts+[('styles','styles.xml')]))
        z.writestr('[Content_Types].xml',head+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+content+'</Types>')
        z.writestr('xl/workbook.xml',head+f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>{tabs}</sheets></workbook>')
        z.writestr('xl/styles.xml',head+f'''<styleSheet xmlns="{main}">
<fonts count="2"><font><sz val="11"/><name val="Microsoft YaHei"/></font><font><b/><sz val="11"/><color rgb="FF1E3E68"/><name val="Microsoft YaHei"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFE1EDFF"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" horizontal="center"/></xf></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''')

def export(result,thumbs,source,out,mode='sku',progress=lambda *a:None,only_report=False):
    summary=review.refresh(result)
    if result['stale']:raise ValueError('批次已失效，请重新核对。')
    if not only_report and (summary['blocked'] or not summary['passed']):
        raise ValueError('尚无可放行商品或抽检未完成，请先复核。')
    out,source=Path(out).resolve(),Path(source).resolve()
    if out.is_relative_to(source): raise ValueError('请选择原图文件夹以外的位置。')
    out.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    stage=out/('图核结果_'+stamp+'_未完成')
    stage.mkdir()
    pics,rows=result['pics'],result['rows']
    good=stage/'已通过图片'
    if not only_report:good.mkdir()
    used=set()
    output={}
    total=summary['copied']
    for r in rows:
        if only_report or not r['release']: continue
        if not r['selected'] or any(i in output for i in r['selected']):raise ValueError('选图冲突，请重新核对。')
        if r['decision']=='keep' and (not r['actor'] or result['policy']=='dual' and
            (not r['firstActor'] or review.namekey(r['actor'])==review.namekey(r['firstActor']))):
            raise ValueError('复核人不完整，请重新审核。')
        prefix=safe(r['sku'])
        unique=prefix
        while unique.casefold() in used: unique+=f"_行{r['line']}"
        used.add(unique.casefold())
        sub=good/unique
        sub.mkdir()
        for n,i in enumerate(r['selected'],1):
            p=pics[i]
            progress(len(output),total,p['path'])
            try: data=source_bytes(source,p)
            except (ValueError,OSError) as e: raise ValueError('原图已发生变化或无法读取，请重新核对。'+p['path']) from e
            stem=Path(p['path']).stem if mode=='original' else f'{unique}_{n:02}'
            ext=Path(p['path']).suffix.lower()
            name=safe(stem) if mode=='original' else stem
            dst=sub/(name+ext)
            idx=1
            while dst.exists():
                idx+=1
                dst=sub/(name+'_'+str(idx)+ext)
            with dst.open('xb') as f: f.write(data)
            output[i]=(r['sku'],dst.relative_to(stage).as_posix())
    header=['源表行号','商品编码','商品名称','处理结果','问题类型','核对依据','复核备注','表格颜色','表格型号','原匹配图片','实际采用图片','副本路径','检查项目','源表文件','工作表']
    header+=['风险分组','审核策略','可放行','应有图数','标准图与外观相似度','初审人','复核人或终审人','操作时间','选图复检']
    allrows,holds=[header],[header]
    policy=result['policyName']+('（已转全检）' if result['escalated'] else '')
    previews=[]
    for r in rows:
        paths=lambda v:'\n'.join(pics[i]['path'] for i in v)
        status=STAT[state(r)]
        if state(r)=='clear' and not r['release']:status='等待抽检'
        if state(r)=='pending' and r['sampled']:status='待抽检'
        risk={'problem':'异常','uncertain':'存疑','normal':'未见异常'}[r['risk']]
        comparison='\n'.join(f"{pics[int(i)]['path']} ↔ {result['refs'][v['ref']]['path']} ({v['score']:.3f})" for i,v in r['comparisons'].items())
        reason=' '.join(r['notes'])
        vals=[r['line'],r['sku'],r['name'],status,'、'.join(r['issues']),reason,r['memo'],r['color'],r['model'],
              paths(r['photos']),paths(r['selected']) if r['release'] else '','\n'.join(output[i][1] for i in r['selected'] if i in output),'、'.join(r['checked']),result['table'],result['sheet'],
              risk,policy+(' · 抽中' if r['sampled'] else ''),'是' if r['release'] else '否',r['qty'],comparison,r['firstActor'],r['actor'],r['reviewedAt'],' '.join(r['reviewChecks'])]
        allrows.append(vals)
        if not r['release']: holds.append(vals)
        small=[]
        for j in r['refs']:
            ref=result['refs'][j]
            if ref['bad']:continue
            small.append('<figure><img loading="lazy" src="data:image/jpeg;base64,'+base64.b64encode(thumbs[ref['digest']]).decode()+'"><figcaption>标准图　'+cell(ref['path'])+'</figcaption></figure>')
        for i in list(dict.fromkeys(r['selected']+r['photos'])):
            p=pics[i]
            src=thumbs.get(p['digest'])
            flag='采用' if r['release'] and i in r['selected'] else '候选' if i in r['selected'] else '未采用'
            tag='<img loading="lazy" src="data:image/jpeg;base64,'+base64.b64encode(src).decode()+'">' if src else '无法预览'
            small.append(f'<figure>{tag}<figcaption>{flag}　{escape(p["path"])}</figcaption></figure>')
        previews.append(f'<article class="{"ok" if r["release"] else "warn"}"><section><b>{status}</b>　{cell(r["sku"])}　{cell(r["name"])}<p>{cell(reason)}</p><p>{cell(r["memo"])}</p><p>{cell(r["actor"])}　{cell(r["reviewedAt"])}</p></section><div>{"".join(small) or "缺图"}</div></article>')
    img=[['原图相对路径','原关联编码','最终采用编码','副本路径','图片尺寸','估计主色','AI 品类候选','识别文字','重复对象','文件问题']]
    for p in pics:
        img.append([p['path'],'、'.join(rows[i]['sku'] for i in p['owners']),*output.get(p['id'],('','')),p['size'],p['color'],p['category'],p['ocr'],p['dup'],p['bad']])
    events=[['操作时间','操作人','源表行号','商品编码','审核操作','所选图片','备注或依据','选图复检提示','转全检']]
    for e in result['log']:
        r=rows[e['id']]
        events.append([e['when'],e['actor'],r['line'],r['sku'],review.ACTIONS[e['step']],paths(e['selected']),e['memo'],' '.join(e['checks']),'是' if e['expanded'] else ''])
    widths=[14,21,28,18,25,58,34,16,22,39,39,54,40,26,20,16,27,13,15,54,18,21,32,55]
    write_book(stage/'核对报告.xlsx',[('待处理商品',widths,holds),('全部商品',widths,allrows),
               ('图片去向',[40,22,22,54,18,16,20,36,36,28],img),('审核记录',[32,18,15,22,16,50,42,54,15],events)])
    (stage/'看图复核.html').write_text(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>看图复核</title>
<style>body{{font:15px/1.6 "Microsoft YaHei",sans-serif;max-width:1080px;margin:auto;padding:4%;color:#19283d;background:#f4f6fa}}article{{background:white;padding:22px;border-radius:14px;margin:14px 0;overflow-wrap:anywhere}}b{{color:#087853}}.warn b{{color:#b74117}}div{{display:flex;flex-wrap:wrap;gap:10px}}figure{{margin:0;width:170px}}img{{object-fit:contain;width:160px;height:126px}}figcaption,p{{color:#52647e;font-size:13px}}input:checked~.ok{{display:none}}</style>
<h1>图核　看图复核</h1><p>{cell(result["table"])}　{policy}　{len(rows)} 款商品　{len(pics)} 张来图　{len(holds)-1} 款待处理　{'仅导出报告' if only_report else f'已整理 {len(output)} 张'}。识别结果供复核，检查范围见核对报告。</p><input type="checkbox" id="f"><label for="f">只看未放行商品</label>{''.join(previews)}''',encoding='utf-8')
    dest=out/('图核结果_'+stamp)
    stage.rename(dest)
    return dict(folder=str(dest),copied=len(output),pending=len(holds)-1,products=summary['passed'],onlyReport=only_report)

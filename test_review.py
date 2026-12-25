"""Acceptance tests for product review policies and non-destructive exports."""
import unittest, tempfile, shutil, json
from unittest.mock import patch
from pathlib import Path
from openpyxl import load_workbook
from PIL import Image
import audit, app, catalog, deliver, review

class Safety(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Windows runners may use an 8.3 alias for TEMP. Match app.scan's
        # canonical root before testing file containment and re-verification.
        self.root=Path(tmp.name).resolve()
        self.src=self.root/'incoming'
        self.src.mkdir()
        self.ref=self.root/'reference'
        self.ref.mkdir()
        self.file=self.root/'goods.csv'
        self.file.write_text('sku,商品名,颜色\nSH1,蓝色运动鞋,蓝色\nSH2,红色运动鞋,红色\n',encoding='utf8')
        for i in [1,2]: shutil.copyfile('assets/item%d.png'%i,self.src/f'SH{i}.png')
    def scan(self,policy='strict',standard=None):
        t=catalog.read_table(self.file)
        self.b,self.h=audit.run(t,self.src,t['mapping'],policy=policy,standard=standard)
        return self.b
    def export(self,report=False):
        return deliver.export(self.b,self.h,self.src,self.root/'out',only_report=report)
    def test_inference_failure_requires_review(self):
        shutil.copyfile('assets/item1.png',self.ref/'SH1.png')
        with patch('reference.embed',side_effect=RuntimeError('unavailable')),patch('vision.category',side_effect=RuntimeError('unavailable')):
            b=self.scan('quick',self.ref)
        self.assertEqual(b['summary']['passed'],0)
        self.assertTrue(all('识别失败' in r['issues'] for r in b['rows']))
        self.assertIn('标准图待核',b['rows'][0]['issues'])
        self.export(True)
    def test_strict_and_reports(self):
        b=self.scan()
        self.assertEqual(b['summary']['passed'],0)
        with self.assertRaises(ValueError):self.export()
        out=Path(self.export(True)['folder'])
        self.assertFalse((out/'已通过图片').exists())
        self.assertEqual(len(list(out.iterdir())),2)
        review.act(b,0,'keep',[0],actor='初审甲')
        self.assertEqual(self.export()['copied'],1)
        review.act(b,0,'',actor='初审甲')
        self.assertEqual(b['summary']['passed'],0)
        self.assertEqual(len(b['log']),2)
    def test_stable_sample_and_revoke(self):
        for policy in ('standard','quick'):
            b=self.scan(policy)
            sample=next(r for r in b['rows'] if r['sampled'])
            self.assertEqual(b['summary']['sample'],1)
            self.assertTrue(b['summary']['blocked'])
            with self.assertRaises(ValueError):self.export()
            review.act(b,sample['id'],'keep',sample['photos'],actor='陈')
            self.assertEqual(self.export()['copied'],2)
            review.act(b,sample['id'],'',actor='陈')
            self.assertTrue(b['summary']['blocked'])
            b=self.scan(policy)
            self.assertTrue(b['rows'][sample['id']]['sampled'])
    def test_escalation_survives_restore_and_undo(self):
        b=self.scan('standard')
        s=next(r for r in b['rows'] if r['sampled'])
        review.act(b,s['id'],'hold',actor='唐')
        self.assertTrue(b['escalated'])
        self.assertFalse(any(review.approved(r) for r in b['rows']))
        review.act(b,s['id'],'',actor='唐')
        events=b['log']
        b=self.scan('standard')
        review.restore(b,events)
        self.assertTrue(b['escalated'])
        self.assertEqual(b['summary']['pending'],2)
        self.assertEqual(b['summary']['passed'],0)
    def test_dual(self):
        b=self.scan('dual')
        with self.assertRaises(ValueError):review.act(b,0,'final',actor='李')
        with self.assertRaises(ValueError):review.act(b,0,'keep',[0])
        review.act(b,0,'keep',[0],actor='QA01')
        with self.assertRaises(ValueError):review.act(b,0,'final',actor='ｑａ 01')
        with self.assertRaises(ValueError):review.act(b,0,'keep',[0],actor='赵')
        with self.assertRaises(ValueError):review.act(b,0,'final',[1],actor='赵')
        with self.assertRaises(ValueError):self.export()
        review.act(b,0,'final',actor='赵')
        data=self.export()
        self.assertEqual(data['products'],1)
        book=load_workbook(Path(data['folder'])/'核对报告.xlsx',read_only=True)
        self.assertEqual(book.sheetnames,['待处理商品','全部商品','图片去向','审核记录'])
        self.assertEqual([r[1] for r in list(book['审核记录'].values)[1:]],['QA01','赵'])
        self.assertEqual([r[4] for r in list(book['审核记录'].values)[1:]],['初审通过','终审通过'])
        book.close()
        review.act(b,0,'',actor='赵')
        self.assertEqual(b['summary']['passed'],0)
    def test_missing_qty(self):
        self.file.write_text('sku,名称,应有图数\nSH1,运动鞋,2\n',encoding='utf8')
        b=self.scan()
        self.assertIn('图片数量不符',b['rows'][0]['issues'])
        with self.assertRaises(ValueError):review.act(b,0,'keep',[0],actor='陈')
        review.act(b,0,'hold',actor='陈')
    def test_missing_visual_evidence_is_not_normal(self):
        self.file.write_text('sku\nSH1\nSH2\n',encoding='utf8')
        b=self.scan('quick')
        self.assertEqual(b['summary']['pending'],2)
        self.assertTrue(all(r['risk']=='uncertain' for r in b['rows']))
    def test_reference(self):
        self.picref('SH1',2);self.picref('SH2',3)
        shutil.copy('assets/item3.png',self.src/'unassigned.png')
        b=self.scan(standard=self.ref)
        self.assertIn('标准图色差',b['rows'][0]['issues'])
        self.assertIn('外观差异较大',b['rows'][1]['issues'])
        self.assertEqual(b['rows'][1]['suggestions'][0]['id'],2)
        self.assertFalse(any(r['selected'] for r in b['rows']))
        with self.assertRaises(ValueError):self.scan(standard=self.src)
    def picref(self,sku,n):shutil.copy(f'assets/item{n}.png',self.ref/(sku+'.png'))
    def test_near_reencode(self):
        with Image.open(self.src/'SH1.png') as im:
            im.convert('RGB').save(self.src/'SH1_alt.jpg',quality=85)
        b=self.scan()
        self.assertIn('疑似重图',b['rows'][0]['issues'])
        self.assertNotIn('重复图片',b['rows'][0]['issues'])
    def test_source_invalidation(self):
        self.picref('SH1',1)
        self.picref('SH2',2)
        olddir=app.data_dir
        self.addCleanup(setattr,app,'data_dir',olddir)
        app.data_dir=self.root/'userdata'
        for path in (self.file,self.ref/'SH1.png',self.src/'SH1.png'):
            t=catalog.read_table(self.file)
            app.scan(t,self.src,t['mapping'],True,False,None,self.ref,'strict')
            b=app.active['batch']
            review.act(b,0,'keep',[0],actor='陈')
            old=path.read_bytes()
            path.write_bytes(old+b'changed')
            with self.assertRaises(ValueError):app.unchanged()
            self.assertTrue(b['stale'])
            self.assertEqual(b['summary']['passed'],0)
            path.write_bytes(old)
    def test_recheck_rejects_files_outside_batch(self):
        with self.assertRaisesRegex(ValueError,'图片路径已变化'):
            audit.source_bytes(self.src,dict(path='../goods.csv',digest=''))
    def test_replacement_ocr_and_backend_checks(self):
        self.file.write_text('sku,名称,型号\nPC,手机壳,iPhone 16\n',encoding='utf8')
        shutil.copy('assets/item4.png',self.src/'z.png')
        b=self.scan()
        self.assertEqual(b['pics'][2]['ocr'],'')
        warnings=audit.evidence(b,b['rows'][0],[2],self.src,{})
        self.assertIn('iPhone 15',warnings[0])
        with self.assertRaises(ValueError):review.act(b,0,'keep',[2],actor='测试',checks=warnings)
    def test_invalid_api(self):
        app.run_demo()
        b=app.active['batch']
        url=app.BASE+'api/'
        c=app.app.test_client()
        fields=dict(revision=b['revision'],version=0,actor='试用',id=0,action='keep',selected=b['rows'][0]['photos'])
        post=lambda path,data:c.post(url+path,json=data,headers={'X-Tuhe':'1'})
        self.assertEqual(post('export',fields).status_code,400)
        self.assertEqual(post('review',fields).status_code,400)
        self.assertEqual(post('review',{**fields,'action':'hold'}).status_code,200)
        self.assertEqual(post('review',{**fields,'id':1,'action':'hold'}).status_code,400)
        self.assertEqual(len(b['log']),1)
if __name__=='__main__':unittest.main(verbosity=2)

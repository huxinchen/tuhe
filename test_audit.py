import csv, tempfile, unittest, hashlib
from pathlib import Path
from openpyxl import load_workbook
import catalog, audit, vision, deliver

DEMO=Path('demo')
class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/'来图'
        self.folder.mkdir()
    def pic(self,name,n=1):
        p=self.folder/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(Path(f'assets/item{n}.png').read_bytes())
        return p
    def check(self,items,ai=False,enc='utf-8-sig'):
        file=self.root/'货品.csv'
        with file.open('w',encoding=enc,newline='') as f:
            w=csv.writer(f)
            w.writerow(['上新批次'])
            w.writerow(['商家编码','标题','颜色','适用型号','图片名'])
            w.writerows(items)
        t=catalog.read_table(file)
        self.assertEqual(t['header'],2)
        return audit.run(t,self.folder,t['mapping'],ai)
    def test_demo(self):
        t=catalog.read_table(DEMO/'夏季上新.xlsx')
        d,h=audit.run(t,DEMO/'供应商来图',t['mapping'])
        self.assertEqual([r['issues'] for r in d['rows']],[['颜色不符'],['型号不符'],['缺图'],['重复图片']]+[[]]*5)
        self.assertEqual([p['ocr'] for p in d['pics'] if p['read']],['iPhone 15'])
        self.assertEqual(d['rows'][-1]['sku'],'0012-BRN')
    def test_prefix_and_charset(self):
        for n,key in enumerate(('0012-BLK','12-BLK','12','12-04')):
            self.pic(key+'_detail.jpg',n+1)
        self.pic('1200.jpg',5)
        d,_=self.check([[k,'商品'] for k in ['0012-BLK','12-BLK','12','12-04']],enc='gb18030')
        for r in d['rows']:
            self.assertEqual(len(r['photos']),1)
            self.assertEqual(d['pics'][r['photos'][0]]['path'],r['sku']+'_detail.jpg')
        self.assertEqual(sum(not p['owners'] for p in d['pics']),1)
    def test_explicit_and_shared(self):
        self.pic('子目录/供应商照片.png')
        self.pic('另一组/供应商照片.png',2)
        d,_=self.check([['A','','','','供应商照片.png'],['B','','','','子目录/供应商照片.png']])
        self.assertIn('同名冲突',d['rows'][0]['issues'])
        self.assertIn('关联冲突',d['rows'][1]['issues'])
        self.assertEqual(len(d['rows'][1]['photos']),1)
    def test_identical_content(self):
        self.pic('A-1.png')
        self.pic('A-2.png')
        self.pic('B.png')
        d,_=self.check([['A'],['B']])
        self.assertEqual(set(d['rows'][0]['issues']),{'跨款同图','重复图片'})
        self.assertEqual(d['rows'][1]['issues'],['跨款同图'])
        with self.assertRaises(ValueError): audit.select(d,0,'keep',[0,1])
    def test_broken_and_duplicate_skus(self):
        self.pic('A/a2.png',3)
        (self.folder/'B.jpg').write_bytes(b'not an image')
        d,_=self.check([['A','款1'],['A','款2'],['B'],['C']])
        self.assertIn('编码重复',d['rows'][0]['issues'])
        self.assertIn('关联冲突',d['rows'][1]['issues'])
        self.assertIn('图片损坏',d['rows'][2]['issues'])
        self.assertEqual(d['rows'][3]['issues'],['缺图'])
        with self.assertRaises(ValueError): audit.select(d,2,'keep',d['rows'][2]['photos'])
    def test_visual_and_model(self):
        self.pic('SH_1.png',2)
        self.pic('SH_2.png',1)
        self.pic('PC.png',3)
        self.pic('PC2.png',4)
        d,_=self.check([['SH','红色运动鞋'],['PC','iPhone 16 手机壳'],['PC2','iPhone 15 手机壳']],True)
        self.assertIn('颜色不符',d['rows'][0]['issues'])
        self.assertEqual(d['pics'][d['rows'][0]['focus']]['path'],'SH_2.png')
        self.assertIn('品类疑似不符',d['rows'][1]['issues'])
        self.assertIn('型号待核',d['rows'][1]['issues'])
        self.assertEqual(d['rows'][2]['issues'],[])
        self.assertEqual(vision.compare_model('iPhone 16','iPhone16 Pro')[1],'型号不符')
        self.assertEqual(vision.compare_model('iPhone 16','iPhone15 iPhone16')[1],'型号待核')
    def test_copy_guards_and_report(self):
        paths=[self.pic('A.png'),self.pic('B.png',2),self.pic('C.png',3)]
        snapshots=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        d,h=self.check([['../outside','=1+2','','','A.png'],['CON','包','','','B.png'],['C','帽子','绿色']])
        r=d['rows'][2]
        self.assertTrue(r['issues'])
        audit.select(d,2,'hold',[],'=10+20')
        for rid in (0,1):audit.select(d,rid,'keep',d['rows'][rid]['photos'],'已核实货号')
        for _ in range(2):
            dest=deliver.export(d,h,self.folder,self.root/'输出')
            out=Path(dest['folder'])
            self.assertEqual(dest['copied'],2)
            self.assertEqual(len(list((out/'已通过图片').rglob('*.png'))),2)
            self.assertFalse((self.root/'outside').exists())
            book=load_workbook(out/'核对报告.xlsx',read_only=True)
            self.assertEqual(book.worksheets[1]['C2'].data_type,'s')
            self.assertEqual(book.worksheets[0]['G2'].data_type,'s')
            book.close()
        self.assertEqual(len(list((self.root/'输出').iterdir())),2)
        self.assertEqual(snapshots,[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])
        with self.assertRaises(ValueError):deliver.export(d,h,self.folder,self.folder/'nested')
        paths[0].write_bytes(b'changed')
        with self.assertRaises(ValueError):deliver.export(d,h,self.folder,self.root/'输出')
    def test_blank_and_map(self):
        with self.assertRaises(ValueError):catalog.records({'headers':['名称'],'rows':[(2,['产品'])]},dict(sku=-1))
        self.assertEqual(catalog.as_text(12.0,'0000'),'0012')
        d,_=self.check([['008','shirt']])
        self.assertEqual(d['rows'][0]['issues'],['缺图'])
    def test_specified_does_not_fall_back(self):
        self.pic('A.png')
        d,_=self.check([['A','','','','no-file.png']])
        self.assertEqual(d['rows'][0]['photos'],[])
        self.assertIn('缺图',d['rows'][0]['issues'])
    def test_product_name_without_code(self):
        self.pic('红色运动鞋_01.png',1)
        f=self.root/'清单.csv'
        f.write_text('商品信息\n红色运动鞋\n白色衬衫\n',encoding='utf8')
        t=catalog.read_table(f)
        d,_=audit.run(t,self.folder,t['mapping'])
        self.assertEqual(d['rows'][0]['issues'],['颜色不符'])
        self.assertEqual(d['rows'][1]['issues'],['缺图'])
if __name__=='__main__':unittest.main(verbosity=2)

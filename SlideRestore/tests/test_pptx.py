import json,unittest,sys
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import xml.etree.ElementTree as E
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import engine
samples=root/'examples'
src=samples/'Reading.pptx'
dst=samples/'Reading_editable.pptx'

class TestReconstruction(unittest.TestCase):
    def setUp(self):
        with ZipFile(dst) as f:
            self.assertIsNone(f.testzip())
            self.doc=E.fromstring(f.read('ppt/slides/slide1.xml'))
        self.texts=[s for s in self.doc.findall('.//{*}sp') if s.find('.//{*}t') is not None]
    def test_source(self):
        with ZipFile(src) as z:d=engine.inspect(z)
        self.assertEqual(len(d['items']),1)
        self.assertEqual(d['slides'][0]['native'],0)
        self.assertEqual(d['items'][0]['area'],1)
    def test_fonts(self):
        ref=json.loads((samples/'review.json').read_text('utf8'))
        self.assertEqual(len(self.texts),11)
        for node,row in zip(self.texts,ref):
            self.assertEqual(node.find('.//{*}t').text,row[4])
            rp=node.find('.//{*}rPr')
            self.assertEqual(int(rp.get('sz')),100*row[5])
            self.assertEqual(int(rp.get('b')),row[6])
            for name in ['ea','latin','cs']:
                self.assertEqual(rp.find('{*}'+name).get('typeface'),'Noto Sans CJK TC')
            self.assertEqual(node.find('.//{*}bodyPr').get('wrap'),'none')
    def test_objects(self):
        self.assertEqual(len(self.doc.findall('.//{*}sp'))-len(self.texts),3)
        ids=[s.get('id') for s in self.doc.findall('.//{*}cNvPr')]
        self.assertEqual(len(ids),len(set(ids)))
    def test_roundtrip(self):
        with ZipFile(src) as z:
            d=engine.inspect(z)
            out=BytesIO();engine.export(src,out,d,{})
            with ZipFile(out) as z2:
                for name in z.namelist():self.assertEqual(z.read(name),z2.read(name))
    def test_custom_text(self):
        o=dict(kind='text',font='PingFang TC',text='文字 & test',pt=17,bold=True,x=1,y=2,w=40,h=10,color='#123456')
        e=E.fromstring(engine.shape(o,5,[0,0,12192000,6858000],1200,675))
        self.assertEqual(e.find('.//{*}ea').get('typeface'),o['font'])
        self.assertEqual(e.find('.//{*}t').text,o['text'])
        self.assertEqual(e.find('.//{*}rPr').get('sz'),'1700')

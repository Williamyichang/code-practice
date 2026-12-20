"""Automatic downloads must still be reusable Agent projects."""
import base64,json,sys
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from agent_package import package
from engine import inspect
from rebuild import read_package,render,digest

class AutomaticExport(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src=(ROOT/'examples'/'Reading.pptx').read_bytes()
        with ZipFile(BytesIO(cls.src)) as z:
            cls.info=inspect(z)
            png=base64.b64encode(z.read(cls.info['items'][0]['media'])).decode()
        obj=dict(x=74,y=255,w=206,h=42,kind='text',id='total',font='Microsoft JhengHei',
                 color='#087c83',bg='#ffffff',pad=2,pt=35,bold=True,spacing=0,text='175 分鐘')
        cls.changes={0:dict(w=1200,h=675,base=png,original=png,objects=[obj])}

    def test_auto_has_pptx_templates_review_and_reopens(self):
        notes=[dict(page=1,reason='測試校對',id='total')]
        blob=package(self.src,self.info,self.changes,{},'test.pptx',review=notes)
        base,doc,state,layout,meta,_=read_package(blob)
        with ZipFile(BytesIO(blob)) as z:
            self.assertEqual(z.read('editable.pptx'),render(base,doc,state))
            self.assertEqual(digest(z.read('editable.pptx')),meta['reference_sha256'])
            self.assertEqual(json.loads(z.read('review.json'))['issues'],notes)
            self.assertEqual(json.loads(z.read('template.json'))['values']['total'],'175 分鐘')
            self.assertIn('175 分鐘',z.read('template.md').decode())

    def test_empty_review_still_generates_result(self):
        blob=package(self.src,self.info,self.changes,{},'test.pptx',review=[])
        with ZipFile(BytesIO(blob)) as z:
            self.assertEqual(json.loads(z.read('review.json'))['issues'],[])
            self.assertIn('editable.pptx',z.namelist())

    def test_manual_keeps_previous_format(self):
        blob=package(self.src,self.info,self.changes,{},'test.pptx')
        with ZipFile(BytesIO(blob)) as z:
            self.assertNotIn('editable.pptx',z.namelist())
            self.assertNotIn('review.json',z.namelist())

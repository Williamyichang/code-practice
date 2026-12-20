from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import base64,json,sys,subprocess
from zipfile import ZipFile
from io import BytesIO
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent_package import package,restore_pixels,standalone
from rebuild import read_package,render,stats,digest,encode
import engine

ROOT=Path(__file__).resolve().parents[1]
class AgentRoundTrip(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=(ROOT/'examples'/'Reading.pptx').read_bytes()
        with ZipFile(BytesIO(cls.source)) as z:
            cls.info=engine.inspect(z)
            raw=z.read(cls.info['items'][0]['media'])
        cls.png=base64.b64encode(raw).decode()
        box=dict(x=45,y=120,w=200,h=44)
        obj=dict(**box,id='title',kind='text',font='Microsoft JhengHei',pt=22,bold=True,spacing=0,
                 color='#23354b',bg='#ffffff',text='資料測試',pad=2,mask=box,role='title')
        cls.changes={0:dict(w=1200,h=675,base=cls.png,original=cls.png,objects=[obj])}
        cls.pack=package(cls.source,cls.info,cls.changes,{},'sample.pptx')
        cls.direct=render(cls.source,cls.info,cls.changes)

    def test_rebuild(self):
        src,info,state,layout,meta,history=read_package(self.pack)
        self.assertEqual(self.direct,render(src,info,state))
        self.assertEqual(digest(self.direct),meta['reference_sha256'])
        self.assertFalse(history)
        self.assertEqual(layout['images'][0]['objects'][0]['text'],'資料測試')

    def test_edit(self):
        layout=read_package(self.pack)[3]
        layout['images'][0]['objects'][0]['text']='New & 中文'
        src,info,state,*_=read_package(self.pack,encode(layout))
        rebuilt=render(src,info,state)
        self.assertEqual([k for k,v in stats(rebuilt).items() if v!=stats(self.direct)[k]],['ppt/slides/slide1.xml'])

    def test_noneditable(self):
        layout=read_package(self.pack)[3]
        layout['images'][0]['objects'][0]['mask']['x']=80
        with self.assertRaises(ValueError):read_package(self.pack,encode(layout))

    def test_bad_values(self):
        for key,val in [('pt',-3),('w',2000),('color','red'),('text',''),('font',None)]:
            layout=read_package(self.pack)[3]
            layout['images'][0]['objects'][0][key]=val
            with self.assertRaises(ValueError):read_package(self.pack,encode(layout))

    def test_asset_mismatch(self):
        buf=BytesIO()
        with ZipFile(BytesIO(self.pack)) as zin,ZipFile(buf,'w') as out:
            for key in zin.namelist():out.writestr(key,b'bad' if key.endswith('_clean.png') else zin.read(key))
        with self.assertRaises(ValueError):read_package(buf.getvalue())

    def test_no_edits(self):
        native=(ROOT/'examples'/'Reading_editable.pptx').read_bytes()
        with ZipFile(BytesIO(native)) as z:info=engine.inspect(z)
        src,info,changes,*_=read_package(package(native,info,{},{} ,'native.pptx'))
        self.assertEqual(stats(native),stats(render(src,info,changes)))

    def test_cutout(self):
        frame={'x':0,'y':0,'w':1200,'h':675}
        picture=dict(**frame,kind='picture',mask=frame,crop=frame,data=self.png,id='crop0',pad=0,bg='#ffffff',color='#123456')
        changes={0:dict(self.changes[0],objects=[picture])}
        src,info,state,*_=read_package(package(self.source,self.info,changes,{},'cut.pptx'))
        self.assertEqual(render(src,info,state),render(src,info,changes))

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'input.zip').write_bytes(self.pack)
            with ZipFile(BytesIO(self.pack)) as z:(root/'rebuild.py').write_bytes(z.read('rebuild.py'))
            cmd=[sys.executable,'-I','-X','utf8','rebuild.py','input.zip','test.pptx','--verify']
            proc=subprocess.run(cmd,cwd=root,capture_output=True,timeout=25)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertTrue(json.loads(proc.stdout)['same_bytes'])
            self.assertEqual((root/'test.pptx').read_bytes(),self.direct)
            self.assertNotEqual(subprocess.run(cmd,cwd=root,capture_output=True,timeout=25).returncode,0)

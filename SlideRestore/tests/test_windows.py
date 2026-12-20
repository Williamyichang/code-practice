from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from runtime_support import ROOT, find_tesseract, ocr_command, language_options

class TestWindowsSupport(TestCase):
    def test_program_files_with_spaces(self):
        with TemporaryDirectory() as td:
            folder=Path(td)/'Program Files'
            target=folder/'Tesseract-OCR'/'tesseract.exe'
            target.parent.mkdir(parents=True);target.touch()
            self.assertEqual(find_tesseract('win32',{'ProgramFiles':str(folder)},lambda _:None,Path(td)),str(target))

    def test_per_user_install(self):
        with TemporaryDirectory() as td:
            folder=Path(td)/'使用者 資料'
            target=folder/'Programs'/'Tesseract-OCR'/'tesseract.exe'
            target.parent.mkdir(parents=True);target.touch()
            self.assertEqual(find_tesseract('win32',{'LOCALAPPDATA':str(folder)},lambda _:None,Path(td)),str(target))

    def test_custom_location(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            exe=root/'辨識 工具.exe';exe.touch()
            (root/'tesseract-path.txt').write_text('"'+str(exe)+'"',encoding='utf-8-sig')
            self.assertEqual(find_tesseract('win32',{},lambda _:None,root),str(exe))

    def test_engines(self):
        self.assertIn('chi_tra+eng',language_options('Languages\r\neng\r\nchi_tra\r\n'))
        self.assertNotIn('chi_tra+eng',language_options('eng\n'))
        with TemporaryDirectory() as td:
            self.assertIsNone(find_tesseract('win32',{},lambda _:None,Path(td)))

    def test_tessdata_dir(self):
        with TemporaryDirectory() as td:
            root=Path(td);assets=root/'tessdata'
            assets.mkdir();(assets/'chi_tra.traineddata').touch()
            self.assertEqual(ocr_command('test',['stdin','stdout','-l','chi_tra'],root),
                  ['test','stdin','stdout','--tessdata-dir',str(assets),'-l','chi_tra'])

    def test_output_in_chinese(self):
        txt='1\t1\t0\t0\t0\t0\t0\t0\t200\t100\t-1\t\r\n5\t1\t1\t1\t1\t1\t5\t10\t50\t20\t95\t繁體中文\r\n'
        with patch.object(app,'TESSERACT','test.exe'),patch.object(app,'engines',return_value={'chi_tra':'test'}),patch.object(subprocess,'run',return_value=subprocess.CompletedProcess([],0,stdout=('level\tpage_num\r\n'+txt).encode('utf-8'))):
            rows=app.ocr(b'image','chi_tra')
            self.assertEqual(rows[0]['text'],'繁體中文')
            self.assertEqual(rows[0]['w'],.25)

    def test_scripts(self):
        for name in ('Start_Windows.bat','Check_Windows.bat'):
            b=(ROOT/name).read_bytes()
            self.assertIn(b'\r\n',b);self.assertNotIn(b'\n',b.replace(b'\r\n',b''))
            self.assertIn(b'%~dp0',b)
        self.assertIn('Microsoft JhengHei',(ROOT/'ui.js').read_text(encoding='utf-8'))

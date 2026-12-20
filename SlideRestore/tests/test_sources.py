import unittest,json,sys
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from sources import read_data
from rebuild import read_package,render,stats
from bindings import layout_with_values

class TemplateReuse(unittest.TestCase):
    def setUp(self):
        self.project=(root/'examples/Reading_agent.zip').read_bytes()
        self.next=(root/'examples/Week2.json').read_bytes()
    def test_reuse(self):
        before=read_package(self.project)
        after=read_package(self.project,layout_with_values(self.project,self.next))
        def geometry(state):
            return [[o.get(k) for k in ('id','x','y','w','h','font','pt','bold','color','spacing')] for o in state[2][0]['objects']]
        self.assertEqual(geometry(before),geometry(after))
        self.assertEqual(after[2][0]['objects'][-1]['chart']['series'][0]['values'],[35,40,25,55,45])
        self.assertIn('200 分鐘',[o.get('text') for o in after[2][0]['objects']])
        orig=stats(render(*before[:3]));updated=stats(render(*after[:3]))
        self.assertEqual(len([k for k in orig if orig[k]!=updated[k]]),3)
    def test_markdown(self):
        md=(root/'examples/template.md').read_bytes()
        changed=read_package(self.project,layout_with_values(self.project,md))
        self.assertEqual(stats(render(*changed[:3])),stats((root/'examples/Reading_editable.pptx').read_bytes()))
        self.assertIn('binding',read_data(md,'md'))
    def test_reject_unknown_id(self):
        j=json.loads(self.next);j['values']['unknown']='x'
        with self.assertRaises(ValueError):layout_with_values(self.project,json.dumps(j).encode())
    def test_reject_axis_overflow(self):
        j=json.loads(self.next)
        next(a for a in j['values'].values() if isinstance(a,dict))['series'][0]['values'][0]=500
        with self.assertRaises(ValueError):read_package(self.project,layout_with_values(self.project,json.dumps(j).encode()))
    def test_xlsx(self):
        a=read_data((root/'examples/Week2.xlsx').read_bytes(),'xlsx')['sheets']
        self.assertEqual(a[0]['rows'][3],['週三','25']);self.assertEqual(a[1]['rows'][2],['175 分鐘','200 分鐘'])
    def test_csv(self):
        self.assertEqual(read_data('欄位,值\n"甲,乙",23'.encode(),'csv')['sheets'][0]['rows'][1],['甲,乙','23'])
    def test_paste(self):
        self.assertEqual(read_data('類別\t值\n甲\t89'.encode(),'txt')['sheets'][0]['rows'][1],['甲','89'])
    def test_json(self):
        self.assertEqual(read_data(b'[{"x":"A","y":7}]','json')['sheets'][0]['rows'][1],['A','7'])
    def test_docx(self):
        d=BytesIO()
        with ZipFile(d,'w') as z:
            z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>測試段落</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(read_data(d.getvalue(),'docx')['sheets'][0]['rows'],[['測試段落']])

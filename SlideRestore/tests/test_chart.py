import unittest,sys,json
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from rebuild import read_package,render,encode

class TestChart(unittest.TestCase):
    def setUp(self):
        self.project=(root/'examples/Reading_agent.zip').read_bytes()
        self.layout=read_package(self.project)[3]
        self.chart=self.layout['images'][0]['objects'][-1]['chart']

    def test_identical(self):
        self.assertEqual(render(*read_package(self.project)[:3]),(root/'examples/Reading_editable.pptx').read_bytes())
        with ZipFile(BytesIO(self.project)) as z:
            chart=json.loads(z.read('details.json'))['pages'][0]['objects'][-1]
            self.assertEqual(chart['chart']['plots'][0]['type'],'lineChart')
            self.assertEqual(chart['box_pt'],[492,165.6,408,157.6])

    def test_column(self):
        self.chart['type']='column'
        self.chart['series'][0]['values'][1]=37
        with ZipFile(BytesIO(render(*read_package(self.project,encode(self.layout))[:3]))) as z:
            part=next(n for n in z.namelist() if n.startswith('ppt/charts/sr_'))
            self.assertIn(b'<c:barChart>',z.read(part))
            self.assertIn(b'<c:v>37</c:v>',z.read(part))
            with ZipFile(BytesIO(z.read(next(n for n in z.namelist() if n.endswith('.xlsx'))))) as book:
                self.assertIn(b'<v>37</v>',book.read('xl/worksheets/sheet1.xml'))

    def test_invalid(self):
        self.chart['series'][0]['values'].pop()
        with self.assertRaises(ValueError):read_package(self.project,encode(self.layout))

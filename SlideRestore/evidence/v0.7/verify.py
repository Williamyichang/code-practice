"""Run with Python 3.9+ from a checkout of SlideRestore. No OCR or network required."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
PACKAGE = HERE / 'Two.zip'
OUTPUT = (HERE / 'Two_editable.pptx').read_bytes()


def check(ok, label):
    if not ok:
        raise ValueError(label)
    print('PASS', label)


def counts(data):
    result = Counter()
    with ZipFile(BytesIO(data)) as deck:
        check(deck.testzip() is None, 'PPTX integrity')
        for page in (1, 2):
            root = ET.fromstring(deck.read(f'ppt/slides/slide{page}.xml'))
            tree = root.find('.//{*}spTree')
            for shape in tree.findall('{*}sp'):
                has_text = any(t.text for t in shape.findall('.//{*}t'))
                result['text' if has_text else 'shape'] += 1
            result['chart'] += len(tree.findall('.//{*}chart'))
            result['picture'] += len(tree.findall('{*}pic'))
    return +result


def verify():
    for entry in (HERE / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        expected, filename = entry.split('  ', 1)
        check(sha256((HERE / filename).read_bytes()).hexdigest() == expected, filename)
    original = (HERE / 'Two.pptx').read_bytes()
    check(counts(original) == Counter(picture=2), 'two image-only slides')
    with ZipFile(PACKAGE) as project:
        check(project.testzip() is None, 'project archive integrity')
        check(project.read('source.pptx') == original, 'source matches input')
        check(project.read('editable.pptx') == OUTPUT, 'ZIP matches UI download')
        template = json.loads(project.read('template.json'))
        check(template['pages'] == 2 and len(template['layout']) == 22, 'layout')
        check(template['source_sha256'] == sha256(original).hexdigest(), 'template source')
        check(project.read('template.json').strip() in project.read('template.md'), 'Markdown embeds matching JSON')
        check(len(json.loads(project.read('review.json'))['issues']) == 3, '3 review flags')
        check(any(o.get('axis', {}).get('source') == 'estimated' for o in template['layout']), 'estimated chart flagged')
    check(counts(OUTPUT) == Counter(text=17, shape=4, chart=1, picture=2), '17 text boxes, 4 shapes, 1 chart and 2 background pictures')
    with TemporaryDirectory() as td:
        target = Path(td) / 'result.pptx'
        # Run the checked-out renderer, never code extracted from the supplied package.
        cmd = [sys.executable, '-B', str(APP / 'rebuild.py'), str(PACKAGE), str(target), '--verify']
        proc = subprocess.run(cmd, capture_output=True, check=True, timeout=90)
        result = json.loads(proc.stdout)
        check(result['same_parts'] and result['same_bytes'] and target.read_bytes() == OUTPUT,
              'offline rebuild matches the UI byte for byte')
    print('PPTX SHA-256', sha256(OUTPUT).hexdigest())


if __name__ == '__main__':
    verify()

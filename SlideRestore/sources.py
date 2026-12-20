"""Convert uploaded data to small, previewable tables or text. Never evaluate formulas."""
import csv,io,json,re
from zipfile import ZipFile
from engine import xml,allof,one,children,rels
from charts import SHEET
from rebuild import require,MB

WORD='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
REL='http://schemas.openxmlformats.org/officeDocument/2006/relationships'

def txt(node):
    return ''.join(c.data for c in node.childNodes if c.nodeType in (3,4)) if node else ''

def text_nodes(node,ns):
    return ''.join(txt(t) for t in allof(node,ns,'t')) if node else ''

def unpack(data):
    archive=ZipFile(io.BytesIO(data))
    require(len(archive.infolist())<5000 and sum(x.file_size for x in archive.infolist())<=90*MB,'原始資料太大，請只保留要使用的工作表。')
    return archive

def table(name,rows):
    result=[]
    for row in rows:
        require(len(row)<=150,'單列上限 150 欄。')
        row=[str(s).replace('\t',' ').replace('\r',' ').replace('\n',' ').strip() for s in row]
        while row and not row[-1]: row.pop()
        if row:result.append(row)
        require(len(result)<=5000,'請先將資料分成每批 5,000 列以內。')
    return {'name':name,'rows':result}

def sheets(data):
    out=[]
    with unpack(data) as z:
        part='xl/workbook.xml';doc=xml(z.read(part));rs=rels(z,part)
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[text_nodes(t,SHEET) for t in allof(xml(z.read('xl/sharedStrings.xml')),SHEET,'si')]
        percents=set()
        if 'xl/styles.xml' in z.namelist():
            styles=xml(z.read('xl/styles.xml')).documentElement
            percent_ids={'9','10'}|{a.getAttribute('numFmtId') for a in allof(styles,SHEET,'numFmt') if '%' in a.getAttribute('formatCode')}
            percents={str(i) for i,x in enumerate(children(one(styles,SHEET,'cellXfs'),SHEET,'xf')) if x.getAttribute('numFmtId') in percent_ids}
        for sheet in allof(doc,SHEET,'sheet'):
            if sheet.getAttribute('state') in ('hidden','veryHidden'):continue
            path=rs.get(sheet.getAttributeNS(REL,'id'))
            if not path or '/worksheets/' not in path:continue
            rows=[]
            for row in allof(xml(z.read(path)),SHEET,'row'):
                if row.getAttribute('hidden') in ('1','true'):continue
                arr=[]
                for cell in children(row,SHEET,'c'):
                    tag=cell.getAttribute('t')
                    v=txt(one(cell,SHEET,'v'))
                    if tag=='s': v=shared[int(v)]
                    elif tag=='inlineStr':v=text_nodes(cell,SHEET)
                    elif tag=='e' or (one(cell,SHEET,'f') and v==''):v='[請核對公式]'
                    elif v and tag in ('','n') and cell.getAttribute('s') in percents:v=f'{float(v)*100:.12g}%'
                    if not v:continue
                    col=0
                    for s in re.match('[A-Z]*',cell.getAttribute('r'))[0]:col=26*col+ord(s)-64
                    col=col or len(arr)+1
                    require(col<=150,'請將要用的資料移到前 150 欄。')
                    arr+=['']*(col-len(arr));arr[col-1]=v
                if arr:rows.append(arr)
            if rows:out.append(table(sheet.getAttribute('name'),rows))
    return out

def word(data):
    out=[];lines=[]
    with unpack(data) as z:
        body=one(xml(z.read('word/document.xml')).documentElement,WORD,'body')
        for el in body.childNodes:
            if el.localName=='p':lines.append([text_nodes(el,WORD)])
            elif el.localName=='tbl':
                out.append(table('表格 '+str(len(out)+1),[[text_nodes(c,WORD) for c in children(tr,WORD,'tc')] for tr in children(el,WORD,'tr')]))
    return ([table('段落',lines)] if lines else [])+out

def read_data(data,ext):
    require(len(data)<=25*MB,'原始資料請控制在 25 MB 內。')
    if ext=='xlsx':out=sheets(data)
    elif ext=='docx':out=word(data)
    elif ext=='pdf':
        try:from pypdf import PdfReader
        except ImportError:raise ValueError('讀取 PDF 需要 pypdf。請執行 Enable_PDF.bat，或複製文字貼入。')
        reader=PdfReader(io.BytesIO(data))
        require(not reader.is_encrypted and len(reader.pages)<=100,'請選擇 100 頁內的未加密 PDF。')
        out=[table('第 '+str(i+1)+' 頁',[[t] for t in (p.extract_text() or '').splitlines()]) for i,p in enumerate(reader.pages)]
    else:
        require(len(data)<=8*MB,'文字資料請控制在 8 MB 內。')
        try:content=data.decode('utf-8-sig')
        except UnicodeDecodeError:content=data.decode('cp950')
        require(ext in ('txt','csv','tsv','md','json'),'請使用 XLSX、CSV、DOCX、PDF、TXT、JSON 或 Markdown。')
        data_block=re.search(r'^```json\s*\n(.*?)\n```',content,re.S|re.M)
        if data_block:content=data_block[1]
        if ext=='json' or content.lstrip().startswith(('{','[')):
            val=json.loads(content)
            if isinstance(val,dict) and ('values' in val and isinstance(val['values'],dict)):
                return {'binding':val}
            if isinstance(val,dict) and 'series' in val and 'categories' in val:
                require(all(len(s['values'])==len(val['categories']) for s in val['series']),'數列長度與分類不符。')
                rows=[['分類']+[s['name'] for s in val['series']]]+[[c]+[s['values'][i] for s in val['series']] for i,c in enumerate(val['categories'])]
            elif isinstance(val,dict):
                if val and all(isinstance(v,list) for v in val.values()):
                    require(len({len(x) for x in val.values()})==1,'各欄長度不一致。')
                    rows=[list(val)]+list(zip(*val.values()))
                else:
                    require(not any(isinstance(v,(list,dict)) for v in val.values()),'請使用平面 JSON，或用模板的 values 欄位。')
                    rows=[[k,v] for k,v in val.items() if v is not None]
            elif isinstance(val,list) and val and all(isinstance(x,dict) for x in val):
                keys=list(dict.fromkeys(k for x in val for k in x))
                require(len(keys)<=150 and len(val)<=4999,'資料筆數或欄數超過限制。')
                rows=[keys]+[[x.get(k,'') for k in keys] for x in val]
            else:
                require(isinstance(val,list) and all(isinstance(x,list) for x in val),'需要欄位與值的 JSON 或表格。')
                rows=val
            out=[table('JSON',rows)]
        elif re.search(r'^\s*\|',content,re.M):
            rows=[];other=[]
            for line in content.splitlines():
                if not line.strip().startswith('|'):other.append([line]);continue
                cells=[s.strip() for s in line.strip().strip('|').split('|')]
                if not all(re.fullmatch(':?-+:?',s) for s in cells):rows.append(cells)
            out=[table('Markdown 表格',rows),table('文字',other)]
        else:
            sep='\t' if '\t' in content else ',' if ext=='csv' or ',' in content.partition('\n')[0] else None
            rows=csv.reader(io.StringIO(content),delimiter=sep) if sep else ([x] for x in content.splitlines())
            out=[table('資料',rows)]
    out=[e for e in out if e['rows']]
    require(out,'沒有可讀的文字或表格。掃描 PDF 請另存圖片後使用文字辨識。')
    require(len(json.dumps(out,ensure_ascii=False))<=8*MB,'資料量過大，請拆開匯入。')
    return {'sheets':out}

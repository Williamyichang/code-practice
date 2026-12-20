"""Native category charts with embedded worksheet, no Office automation."""
from io import BytesIO
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED
import re,math

CH='http://schemas.openxmlformats.org/drawingml/2006/chart'
SHEET='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
CHART_MIME='application/vnd.openxmlformats-officedocument.drawingml.chart+xml'
BOOK_MIME='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
CR='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
CPKG='http://schemas.openxmlformats.org/package/2006/relationships'
CART='http://schemas.openxmlformats.org/drawingml/2006/main'

def valid_chart(d):
    def num(v):return type(v) in (int,float) and -1e15<=v<=1e15 and math.isfinite(v)
    def label(v):return isinstance(v,str) and bool(v.strip()) and len(v)<=150 and not re.search(r'[\x00-\x1f\ud800-\udfff\ufffe\uffff]',v)
    if not isinstance(d,dict) or d.get('type') not in ('line','column'):
        raise ValueError('圖表須為 line 或 column。')
    cats,series=d.get('categories'),d.get('series')
    if not isinstance(cats,list) or not 1<=len(cats)<=1000 or not all(map(label,cats)):
        raise ValueError('圖表需要 1 到 1000 筆分類名稱。')
    if not isinstance(series,list) or not 1<=len(series)<=8:raise ValueError('圖表需要 1 到 8 組數列。')
    low,high,step=d.get('min'),d.get('max'),d.get('step')
    if not num(low) or not num(high) or not low<high or not num(step) or not 0<step<=high-low or (high-low)/step>100:
        raise ValueError('請檢查縱軸上下限與刻度間距。')
    unit=d.get('unit','')
    if not isinstance(unit,str) or len(unit)>12 or (unit and (not label(unit) or re.search(r'["\\]',unit))):
        raise ValueError('單位最多 12 字，請勿使用雙引號或反斜線。')
    if d.get('source') not in ('manual','reviewed-example','estimated','agent-confirmed'):
        raise ValueError('請標明圖表資料來源。')
    for s in series:
        if not isinstance(s,dict) or not label(s.get('name')) or not re.fullmatch(r'#[a-fA-F0-9]{6}',str(s.get('color'))):
            raise ValueError('請填寫數列名稱與 #RRGGBB 色碼。')
        vals=s.get('values')
        if not isinstance(vals,list) or len(vals)!=len(cats) or not all(num(v) and low<=v<=high for v in vals):
            raise ValueError('數列須逐列對應分類，所有值皆須在縱軸範圍內。')

def chart_book(d,zip_cls):
    buf=BytesIO()
    def rel(typ,path):
        return f'<Relationships xmlns="{CPKG}"><Relationship Id="rId1" Type="{CR}/{typ}" Target="{path}"/></Relationships>'
    with zip_cls(buf,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>''')
        z.writestr('_rels/.rels',rel('officeDocument','xl/workbook.xml'))
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{SHEET}" xmlns:r="{CR}"><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels',rel('worksheet','worksheets/sheet1.xml'))
        rows=[['分類']+[s['name'] for s in d['series']]]
        rows.extend([cat]+[s['values'][n] for s in d['series']] for n,cat in enumerate(d['categories']))
        def cell(col,row,x):
            ref=chr(65+col)+str(row)
            if isinstance(x,str):return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(x)}</t></is></c>'
            return f'<c r="{ref}"><v>{x}</v></c>'
        body=''.join(f'<row r="{j}">'+''.join(cell(i,j,v) for i,v in enumerate(row))+'</row>' for j,row in enumerate(rows,1))
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{SHEET}"><dimension ref="A1:{chr(65+len(d["series"]))}{len(rows)}"/><sheetData>{body}</sheetData></worksheet>')
    return buf.getvalue()

def chart_xml(d,bg):
    valid_chart(d)
    line=d['type']=='line'
    cat=d['categories']
    size=len(cat)
    def cache(seq,col,numeric=False,title=False):
        f='Data!$'+col+('$1' if title else '$2:$'+col+'$'+str(size+1))
        tag='num' if numeric else 'str'
        fmt='<c:formatCode>General</c:formatCode>' if numeric else ''
        data=''.join(f'<c:pt idx="{i}"><c:v>{escape(str(v))}</c:v></c:pt>' for i,v in enumerate(seq))
        return f'<c:{tag}Ref><c:f>{f}</c:f><c:{tag}Cache>{fmt}<c:ptCount val="{len(seq)}"/>{data}</c:{tag}Cache></c:{tag}Ref>'
    series=''
    for i,s in enumerate(d['series']):
        col=chr(66+i)
        ink=f'<a:solidFill><a:srgbClr val="{s["color"][1:]}"/></a:solidFill>'
        style=(f'<c:spPr><a:ln w="25400">{ink}</a:ln></c:spPr><c:marker><c:symbol val="circle"/><c:size val="5"/><c:spPr>{ink}<a:ln><a:noFill/></a:ln></c:spPr></c:marker>'
               if line else f'<c:spPr>{ink}<a:ln><a:noFill/></a:ln></c:spPr><c:invertIfNegative val="0"/>')
        smooth='<c:smooth val="0"/>' if line else ''
        series+=f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/><c:tx>{cache([s["name"]],col,title=True)}</c:tx>{style}<c:cat>{cache(cat,"A")}</c:cat><c:val>{cache(s["values"],col,True)}</c:val>{smooth}</c:ser>'
    fmt=quoteattr('General'+('"'+d['unit']+'"' if d.get('unit') else ''))
    labels=(f'<c:dLbls><c:numFmt formatCode={fmt} sourceLinked="0"/><c:dLblPos val="{"t" if line else "outEnd"}"/><c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/></c:dLbls>' if size*len(d['series'])<=12 else '<c:dLbls><c:showVal val="0"/></c:dLbls>')
    typ='lineChart' if line else 'barChart'
    settings='<c:grouping val="standard"/>' if line else '<c:barDir val="col"/><c:grouping val="clustered"/>'
    more='<c:marker val="1"/><c:smooth val="0"/>' if line else '<c:gapWidth val="150"/>'
    legend='<c:legend><c:legendPos val="b"/><c:overlay val="0"/></c:legend>' if len(d['series'])>1 or (d.get('source')=='estimated' and d['series'][0]['name']=='推估值') else ''
    return f'''<c:chartSpace xmlns:c="{CH}" xmlns:a="{CART}" xmlns:r="{CR}">
<c:lang val="zh-TW"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>
<c:{typ}>{settings}<c:varyColors val="0"/>{series}{labels}{more}<c:axId val="101"/><c:axId val="102"/></c:{typ}>
<c:catAx><c:axId val="101"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/><c:axPos val="b"/><c:majorTickMark val="none"/><c:tickLblPos val="low"/><c:crossAx val="102"/><c:crosses val="autoZero"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/></c:catAx>
<c:valAx><c:axId val="102"/><c:scaling><c:orientation val="minMax"/><c:max val="{d['max']}"/><c:min val="{d['min']}"/></c:scaling><c:delete val="0"/><c:axPos val="l"/>
<c:majorGridlines><c:spPr><a:ln w="9525"><a:solidFill><a:srgbClr val="C4CDD5"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>
<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:crossAx val="101"/><c:crosses val="autoZero"/><c:crossBetween val="between"/><c:majorUnit val="{d['step']}"/></c:valAx>
</c:plotArea>{legend}<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>
<c:spPr><a:solidFill><a:srgbClr val="{bg}"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr>
<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="1100"><a:solidFill><a:srgbClr val="23354B"/></a:solidFill></a:defRPr></a:pPr><a:endParaRPr lang="zh-TW"/></a:p></c:txPr>
<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>'''

def write_chart(out,name,d,bg,zip_cls):
    path='ppt/charts/'+name+'.xml'
    book='ppt/embeddings/'+name+'.xlsx'
    out.writestr(path,chart_xml(d,bg))
    out.writestr('ppt/charts/_rels/'+name+'.xml.rels',f'<Relationships xmlns="{CPKG}"><Relationship Id="rId1" Type="{CR}/package" Target="../embeddings/{name}.xlsx"/></Relationships>')
    out.writestr(book,chart_book(d,zip_cls),compress_type=0)
    return {path:CHART_MIME,book:BOOK_MIME}

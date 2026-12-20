"""Read original Open XML parts and patch only the pictures selected for conversion."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.dom import minidom
from xml.sax.saxutils import escape, quoteattr
from urllib.parse import unquote
import posixpath, base64, re, math, hashlib
from zipfile import ZipInfo
from charts import CH,write_chart,valid_chart

P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
EMU=12700

def xml(b):
    if len(b)>32*1024**2 or b'<!DOCTYPE' in b.upper() or b'\0' in b:
        raise ValueError('不支援此 XML 編碼、文件類型或過大頁面。')
    return minidom.parseString(b)

def children(n,ns,tag):
    return [v for v in n.childNodes if v.namespaceURI==ns and v.localName==tag] if n else []
def one(n,ns,tag):
    return next(iter(children(n,ns,tag)),None)
def allof(n,ns,tag):
    return n.getElementsByTagNameNS(ns,tag)
def relfile(path):
    return posixpath.join(posixpath.dirname(path),'_rels',posixpath.basename(path)+'.rels')
def rels(z,path):
    result={}
    if relfile(path) in z.namelist():
        for r in allof(xml(z.read(relfile(path))),PKG,'Relationship'):
            if r.getAttribute('TargetMode')=='External':continue
            target=posixpath.normpath(posixpath.join(posixpath.dirname(path),unquote(r.getAttribute('Target')))).lstrip('/')
            if target in z.namelist():result[r.getAttribute('Id')]=target
    return result

def parts(d):
    tree=one(one(d.documentElement,P,'cSld'),P,'spTree')
    bg=one(one(one(d.documentElement,P,'cSld'),P,'bg'),P,'bgPr')
    yield from [(pic,one(pic,P,'blipFill')) for pic in children(tree,P,'pic')]
    if one(bg,A,'blipFill'):yield None,one(bg,A,'blipFill')

def get_frame(pic,fill,size):
    if not fill or one(fill,A,'tile'):return
    b=one(fill,A,'blip')
    if not b or not b.getAttributeNS(R,'embed'):return
    if any(v.nodeType==1 and v.localName!='extLst' for v in b.childNodes):return
    if any(v.localName=='svgBlip' for v in b.getElementsByTagName('*')):return
    rect=one(one(fill,A,'stretch'),A,'fillRect')
    if rect and any(int(rect.getAttribute(k) or 0) for k in 'ltrb'):return
    box=[0,0,*size]
    if pic:
        sp=one(pic,P,'spPr')
        xf=one(sp,A,'xfrm')
        geom=one(sp,A,'prstGeom')
        if one(sp,A,'custGeom') or (geom and geom.getAttribute('prst')!='rect'):return
        if not xf or any(xf.getAttribute(k) not in ('','0','false') for k in ['flipH','flipV','rot']):return
        off,ext=one(xf,A,'off'),one(xf,A,'ext')
        if not off or not ext:return
        box=[int(n.getAttribute(k)) for n,k in [(off,'x'),(off,'y'),(ext,'cx'),(ext,'cy')]]
    if min(box[2:])<=0:return
    crop=one(fill,A,'srcRect')
    cuts=[int(crop.getAttribute(k) or 0)/100000 for k in 'ltrb'] if crop else [0]*4
    if min(cuts)<0 or cuts[0]+cuts[2]>=1 or cuts[1]+cuts[3]>=1:return
    return b.getAttributeNS(R,'embed'),box,cuts

def inspect(z):
    files=z.infolist()
    if len(files)>15000 or sum(i.file_size for i in files)>600*1024**2 or len(set(z.namelist()))!=len(files):
        raise ValueError('簡報解壓後超過 600 MB、項目過多或有重複項目。')
    if any('vbaproject' in i.filename.lower() or i.filename.startswith('_xmlsignatures/') for i in files):
        raise ValueError('請另存為不含巨集與數位簽章的 PPTX。')
    main='ppt/presentation.xml'
    d=xml(z.read(main))
    size=one(d.documentElement,P,'sldSz')
    if not size:raise ValueError('需要標準 PowerPoint PPTX。請在 PowerPoint 另存新檔。')
    size=[int(size.getAttribute(k)) for k in ['cx','cy']]
    links=rels(z,main)
    slides=[];items=[]
    for idx,s in enumerate(children(one(d.documentElement,P,'sldIdLst'),P,'sldId')):
        path=links[s.getAttributeNS(R,'id')]
        doc=xml(z.read(path));rs=rels(z,path)
        slide={'page':idx+1,'path':path,'native':sum(bool(t.firstChild) for t in allof(doc,A,'t')),
               'charts':len(allof(doc,P,'graphicFrame')),'skipped':len(allof(doc,P,'pic')),'ids':[]}
        slides.append(slide)
        for slot,(pic,fill) in enumerate(parts(doc)):
            if pic is None:slide['skipped']+=1
            g=get_frame(pic,fill,size)
            if not g:continue
            rid,box,crop=g
            media=rs.get(rid,'')
            if not media.lower().endswith(('.png','.jpg','.jpeg','.bmp','.webp')):continue
            if z.getinfo(media).file_size>60*1024**2:continue
            uid=len(items)
            slide['skipped']-=1;slide['ids'].append(uid)
            items.append(dict(id=uid,page=idx+1,slot=slot,box=box,crop=crop,media=media,
                              bg=pic is None,area=box[2]*box[3]/size[0]/size[1]))
        slide['ids'].sort(key=lambda i:-items[i]['area'])
    if not slides:raise ValueError('沒有找到投影片。')
    return dict(size=size,slides=slides,items=items)

def clean(t):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]','',str(t))
def color(v):
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',v):raise ValueError('色碼不正確。')
    return v[1:].upper()
def png(b):
    data=base64.b64decode(b.split(',',1)[-1],validate=True)
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('底圖編碼失敗。')
    return data

def shape(o,uid,frame,w,h,imgid=None):
    sx,sy=frame[2]/w,frame[3]/h
    x,y,cx,cy=[round(float(o[k])*sc) for k,sc in zip(('x','y','w','h'),(sx,sy,sx,sy))]
    x+=frame[0];y+=frame[1]
    kind=o['kind']
    ns=f'xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"'
    if kind=='chart':
        if o.get('chart') is None:kind='picture'
        else:
            return (f'<p:graphicFrame {ns} xmlns:c="{CH}"><p:nvGraphicFramePr><p:cNvPr id="{uid}" name="圖表 {uid}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
                    f'<p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></p:xfrm><a:graphic><a:graphicData uri="{CH}"><c:chart r:id="{imgid}"/></a:graphicData></a:graphic></p:graphicFrame>')
    name={'text':'文字','picture':'圖片','rect':'矩形','ellipse':'橢圓'}[kind]
    prop=f'<p:cNvPr id="{uid}" name="{name} {uid}"/>'
    xfrm=f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{max(1,cx)}" cy="{max(1,cy)}"/></a:xfrm>'
    geo='ellipse' if kind=='ellipse' else 'rect'
    geom=f'<a:prstGeom prst="{geo}"><a:avLst/></a:prstGeom>'
    if kind=='picture':
        return f'<p:pic {ns}><p:nvPicPr>{prop}<p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="{imgid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{xfrm}{geom}</p:spPr></p:pic>'
    ink=f'<a:solidFill><a:srgbClr val="{color(o["color"])}"/></a:solidFill>'
    tx='';box='';fill=ink
    if kind=='text':
        box=' txBox="1"';fill='<a:noFill/>'
        font=quoteattr(clean(o['font'])[:120] or 'Arial')
        sz=max(100,min(400000,round(o['pt']*100)))
        bold=int(bool(o.get('bold')))
        spacing=max(-400000,min(400000,round(o.get('spacing',0)*100)))
        text=escape(clean(o['text'])[:20000])
        tx=f'''<p:txBody><a:bodyPr wrap="none" lIns="0" rIns="0" tIns="0" bIns="0" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/>
        <a:p><a:pPr algn="l" marL="0" indent="0"><a:lnSpc><a:spcPct val="100000"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr>
        <a:r><a:rPr lang="zh-TW" altLang="en-US" sz="{sz}" b="{bold}" spc="{spacing}">{ink}<a:latin typeface={font}/><a:ea typeface={font}/><a:cs typeface={font}/></a:rPr><a:t>{text}</a:t></a:r></a:p></p:txBody>'''
    return f'<p:sp {ns}><p:nvSpPr>{prop}<p:cNvSpPr{box}/><p:nvPr/></p:nvSpPr><p:spPr>{xfrm}{geom}{fill}<a:ln><a:noFill/></a:ln></p:spPr>{tx}</p:sp>'

class StableZip(ZipFile):
    """Fixed ZIP metadata for reproducible local and agent exports."""
    def writestr(self,name,data,compress_type=None,compresslevel=None):
        zi=ZipInfo(name,(2000,1,1,0,0,0))
        zi.create_system=3
        zi.external_attr=0o600 << 16
        return super().writestr(zi,data,compress_type=self.compression if compress_type is None else compress_type,
                                compresslevel=4 if compresslevel is None else compresslevel)

def export(source,dest,info,changes):
    """Retain the input ZIP parts, including existing native objects, notes and masters."""
    with ZipFile(source) as z, StableZip(dest,'w',ZIP_DEFLATED,compresslevel=4) as out:
        new={};counter=0;overrides={}
        token=hashlib.sha256(z.read('ppt/presentation.xml')).hexdigest()[:12]
        while any('/sr_'+token+'_' in n for n in z.namelist()):
            token+='x'
        for slide in info['slides']:
            ids=[i for i in slide['ids'] if i in changes]
            if not ids:continue
            path=slide['path'];rp=relfile(path)
            doc=xml(z.read(path));rs=xml(z.read(rp))
            used={r.getAttribute('Id') for r in allof(rs,PKG,'Relationship')}
            nodes=list(parts(doc))
            tree=allof(doc,P,'spTree')[0]
            uid=max([int(t.getAttribute('id') or 0) for t in allof(doc,P,'cNvPr')]+[1])
            def media(data,chart=None):
                nonlocal counter
                counter+=1
                name=f'sr_{token}_{counter}'
                while name in used:
                    counter+=1
                    name=f'sr_{token}_{counter}'
                used.add(name)
                if chart is None:
                    dst=f'ppt/media/{name}.png'
                    out.writestr(dst,data,compress_type=0)
                else:
                    dst=f'ppt/charts/{name}.xml'
                    overrides.update(write_chart(out,name,chart['chart'],color(chart['bg']),StableZip))
                rel=rs.createElementNS(PKG,'Relationship')
                rel.setAttribute('xmlns',PKG);rel.setAttribute('Id',name)
                rel.setAttribute('Type',R+('/image' if chart is None else '/chart'))
                rel.setAttribute('Target',posixpath.relpath(dst,posixpath.dirname(path)))
                rs.documentElement.appendChild(rel)
                return name
            for i in ids:
                item=info['items'][i];pic,fill=nodes[item['slot']]
                change=changes[i];w,h=change['w'],change['h']
                blip=one(fill,A,'blip')
                if change.get('base'):
                    orig=blip.getAttributeNodeNS(R,'embed')
                    orig.value=media(png(change['base']))
                    for cut in children(fill,A,'srcRect'):fill.removeChild(cut)
                if pic:before=pic.nextSibling
                else:before=next((n for n in tree.childNodes if n.nodeType==1 and n.localName not in ('nvGrpSpPr','grpSpPr')),None)
                for o in change['objects']:
                    uid+=1
                    if o['kind']=='chart' and o.get('chart') is not None:rid=media(None,o)
                    else:rid=media(png(o['data'])) if o['kind'] in ('picture','chart') else None
                    fragment=xml(shape(o,uid,item['box'],w,h,rid).encode())
                    tree.insertBefore(doc.importNode(fragment.documentElement,True),before)
            new[path]=doc.toxml(encoding='UTF-8');new[rp]=rs.toxml(encoding='UTF-8')
        if counter:
            ct=xml(z.read('[Content_Types].xml'))
            if not any(n.getAttribute('Extension').lower()=='png' for n in allof(ct,CT,'Default')):
                elem=ct.createElementNS(CT,'Default');elem.setAttribute('xmlns',CT)
                elem.setAttribute('Extension','png');elem.setAttribute('ContentType','image/png')
                ct.documentElement.insertBefore(elem,ct.documentElement.firstChild)
            for name,typ in overrides.items():
                elem=ct.createElementNS(CT,'Override');elem.setAttribute('xmlns',CT)
                elem.setAttribute('PartName','/'+name);elem.setAttribute('ContentType',typ)
                ct.documentElement.appendChild(elem)
            new['[Content_Types].xml']=ct.toxml(encoding='UTF-8')
        for entry in z.infolist():
            name=entry.filename
            out.writestr(name,new[name] if name in new else z.read(entry),compress_type=entry.compress_type)

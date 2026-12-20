"""Read-only map of the final deck. Keep original XML as authority for native styling."""
from engine import xml,rels,allof,one,A,P,R,CH,EMU,children
from zipfile import ZipFile
from io import BytesIO
import math

def attr(n,k='val'):
    return n.getAttribute(k) or None if n else None

def first(n,ns,k):
    return next(iter(allof(n,ns,k)),None) if n else None

def value(n):
    return ''.join(q.data for q in n.childNodes if q.nodeType in (3,4)) if n else None

def fmt(x):
    try:
        v=float(x)
        if math.isfinite(v):return v
    except (ValueError,TypeError):pass
    return x

def points(n,numeric=False):
    refs=[]
    if n:
        for p in allof(n,CH,'pt'):
            v=value(one(p,CH,'v'))
            refs.append(dict(index=fmt(attr(p,'idx')),value=fmt(v) if numeric else v))
    return dict(formula=value(first(n,CH,'f')),points=refs)

def chart_detail(z,path):
    d=xml(z.read(path))
    plots=[]
    for plot in (first(d,CH,'plotArea') or d).childNodes:
        if plot.namespaceURI!=CH or not plot.localName.endswith('Chart'):continue
        series=[]
        for s in children(plot,CH,'ser'):
            vals=one(s,CH,'val') or one(s,CH,'yVal')
            name=one(s,CH,'tx')
            series.append(dict(name=value(first(name,CH,'v')) or value(first(name,A,'t')),
                categories=points(one(s,CH,'cat') or one(s,CH,'xVal')),values=points(vals,True),
                color=attr(first(one(s,CH,'spPr'),A,'srgbClr')),format=value(first(vals,CH,'formatCode'))))
        plots.append(dict(type=plot.localName,direction=attr(one(plot,CH,'barDir')),series=series))
    axes=[dict(position=attr(one(a,CH,'axPos')),minimum=fmt(attr(first(a,CH,'min'))),
               maximum=fmt(attr(first(a,CH,'max'))),step=fmt(attr(one(a,CH,'majorUnit'))),
               number_format=attr(one(a,CH,'numFmt'),'formatCode')) for a in allof(d,CH,'valAx')]
    return dict(part=path,plots=plots,axes=axes,internal_parts=rels(z,path),data_origin='chart_xml_cache')

def frame(n):
    x=one(n,P,'xfrm') or one(one(n,P,'spPr') or one(n,P,'grpSpPr'),A,'xfrm')
    off=one(x,A,'off');ext=one(x,A,'ext')
    if not off or not ext:return {}
    box=[int(attr(el,k) or 0) for el,k in ((off,'x'),(off,'y'),(ext,'cx'),(ext,'cy'))]
    result=dict(box_emu=box,box_pt=[round(v/EMU,5) for v in box],rotation_degrees=float(attr(x,'rot') or 0)/60000)
    if one(x,A,'chOff'):
        result['child_origin_emu']=[attr(one(x,A,'chOff'),k) for k in ('x','y')]
        result['child_size_emu']=[attr(one(x,A,'chExt'),k) for k in ('cx','cy')]
    return result

def describe(z,n,rs,lookup):
    pr=first(n,P,'cNvPr')
    oid=int(attr(pr,'id') or 0)
    result=dict(shape_id=oid,name=attr(pr,'name'),kind=n.localName,**frame(n))
    if oid in lookup:result.update(lookup[oid])
    if n.localName=='grpSp':
        result['children_in_group_space']=describe_tree(z,n,rs,{})
        return result
    sp=one(n,P,'spPr')
    if sp:
        result['geometry']=attr(one(sp,A,'prstGeom'),'prst') or ('custom' if one(sp,A,'custGeom') else None)
        result['fill_rgb']=attr(first(one(sp,A,'solidFill'),A,'srgbClr'))
        result['line_rgb']=attr(first(one(sp,A,'ln'),A,'srgbClr'))
    blip=first(n,A,'blip')
    if blip:result['image_part']=rs.get(blip.getAttributeNS(R,'embed'))
    runs=[]
    for t in allof(n,A,'t'):
        p=one(t.parentNode,A,'rPr')
        runs.append(dict(text=value(t),font=attr(one(p,A,'latin'),'typeface'),east_asian=attr(one(p,A,'ea'),'typeface'),
                    pt=float(attr(p,'sz'))/100 if attr(p,'sz') else None,bold=attr(p,'b'),rgb=attr(first(p,A,'srgbClr'))))
    if runs:result['runs']=runs
    ch=first(n,CH,'chart')
    if ch:
        path=rs.get(ch.getAttributeNS(R,'id'))
        try:result['chart']=chart_detail(z,path) if path else {'status':'external_or_unresolved'}
        except Exception:result['chart']=dict(part=path,status='read_source_xml')
    if first(n,A,'tbl'):result['table']=True
    return result

def describe_tree(z,tree,rs,lookup):
    shapes=[]
    for n in tree.childNodes:
        if n.namespaceURI==P and n.localName in ('sp','pic','graphicFrame','cxnSp','grpSp'):
            try:entry=describe(z,n,rs,lookup)
            except Exception:entry=dict(kind=n.localName,status='read_source_xml')
            shapes.append(dict(z_order=len(shapes),**entry))
    return shapes

def inventory(src,reference,layout):
    doc=dict(reference='exported_pptx',coordinates='x, y, width, height from top left. Group children use parent coordinates.',
        slide_size_emu=layout['slide_size_emu'],slide_size_pt=[v/EMU for v in layout['slide_size_emu']],pages=[])
    by_id={p['image_id']:p for p in layout['images']}
    with ZipFile(BytesIO(src)) as old,ZipFile(BytesIO(reference)) as new:
        for s in layout['slides']:
            path=s['path']
            uid=max([int(attr(q,'id') or 0) for q in allof(xml(old.read(path)),P,'cNvPr')]+[1])
            lookup={}
            for i in s['ids']:
                if i not in by_id:continue
                for o in by_id[i]['objects']:
                    uid+=1
                    lookup[uid]=dict(layout_id=o['id'],image_id=i)
                    if o['kind']=='chart':
                        lookup[uid]['data_source']=o['chart']['source'] if o.get('chart') else 'pending'
                        lookup[uid]['region_asset']=o['asset']
            page=xml(new.read(path));rs=rels(new,path)
            bg=first(first(page,P,'bg'),A,'blip')
            doc['pages'].append(dict(page=s['page'],part=path,background=rs.get(bg.getAttributeNS(R,'embed')) if bg else None,
                objects=describe_tree(new,first(page,P,'spTree'),rs,lookup)))
    return doc

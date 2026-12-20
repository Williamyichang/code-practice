"""Write a bundle containing an offline renderer and agent-readable intermediate files."""
from pathlib import Path
from io import BytesIO
import re
from zipfile import ZIP_DEFLATED
from inventory import inventory
from bindings import template_files
from engine import StableZip,png,export
from rebuild import (encode,FORMAT,MB,digest,stats,require,verify_layout,locked_hash,png_size)

ROOT=Path(__file__).resolve().parent

def standalone():
    charts=(ROOT/'charts.py').read_text(encoding='utf-8')
    engine=charts+'\n'+re.sub(r'^from charts import .+$','',(ROOT/'engine.py').read_text(encoding='utf-8'),flags=re.M)
    cli=(ROOT/'rebuild.py').read_text(encoding='utf-8')
    bind=(ROOT/'bindings.py').read_text(encoding='utf-8')
    return (engine+'\n'+bind+'\n'+re.sub(r'^from (engine|bindings) import .+$','',cli,flags=re.M)).encode()

def signature(o):
    return {k:o.get(k) for k in ('mask','pad','bg','crop','kind')}

def restore_pixels(data,stored):
    """Use exported PNGs when masks are unchanged, even after a browser change."""
    if not stored or (data['w'],data['h'])!=(stored['w'],stored['h']):return data
    if [signature(o) for o in data['objects']]==[signature(o) for o in stored['objects']]:
        data['base']=stored['base']
        for new,old in zip(data['objects'],stored['objects']):
            if 'data' in old and not new.get('replacement'):new['data']=old['data']
    return data

def package(src,info,changes,history,source_name,*,review=None):
    layout=dict(format=FORMAT,source_sha256=digest(src),source_name=source_name,
                slide_size_emu=info['size'],slides=info['slides'],images=[])
    output=BytesIO()
    export(BytesIO(src),output,info,changes)
    ref=output.getvalue()
    manifest=dict(format=FORMAT,source_sha256=layout['source_sha256'],reference_sha256=digest(ref),
                  reference_parts=stats(ref),assets={})
    del output
    result=BytesIO()
    with StableZip(result,'w',ZIP_DEFLATED) as z:
        z.writestr('source.pptx',src,compress_type=0)
        # The same archive can be opened as an Agent ZIP. No second render.
        if review is not None:
            z.writestr('editable.pptx',ref,compress_type=0)
            z.writestr('review.json',encode(dict(source_sha256=layout['source_sha256'],
                       pages=len(info['slides']),issues=review)))
        def asset(name,string):
            image=png(string)
            key='assets/'+name+'.png'
            manifest['assets'][key]=digest(image)
            z.writestr(key,image,compress_type=0)
            return key
        for item in info['items']:
            i=item['id']
            if i not in changes:continue
            data=changes[i]
            prefix=f"p{item['page']:03}_i{i:03}"
            objects=[]
            for idx,obj in enumerate(data['objects']):
                o=dict(obj)
                o.setdefault('id',prefix+f'_o{idx:04}')
                if o['kind'] in ('picture','chart'):
                    o['asset']=asset(prefix+f'_cut_{idx:04}',o.pop('data'))
                objects.append(o)
            layout['images'].append(dict(image_id=i,page=item['page'],frame_emu=item['box'],
                    width_px=data['w'],height_px=data['h'],original=asset(prefix+'_original',data['original']),
                    background=asset(prefix+'_clean',data['base']),objects=objects))
        manifest['structure_sha256']=locked_hash(layout)
        verify_layout(layout,info,manifest)
        for name,value,limit in [('layout.json',layout,50),('details.json',inventory(src,ref,layout),80),('manifest.json',manifest,6),
                        ('ocr.json',dict(format=FORMAT,images=history),30)]:
            raw=encode(value)
            require(len(raw)<=limit*MB,name+' 過大，請分批處理')
            z.writestr(name,raw)
        for suffix,content in zip(('json','md'),template_files(layout)):
            z.writestr('template.'+suffix,content)
        z.writestr('AGENT.md',(ROOT/'AGENT.md').read_bytes())
        z.writestr('rebuild.py',standalone())
        require(len(z.infolist())<=25000 and sum(i.file_size for i in z.infolist())<=700*MB,'素材合計過大，請分批匯出')
    require(result.tell()<=400*MB,'資料包超過 400 MB，請分批匯出')
    return result.getvalue()

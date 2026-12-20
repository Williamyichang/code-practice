"""SlideRestore 0.6. Offline Agent package reader and command line renderer."""
import argparse, base64, hashlib, json, math, os, re, sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, BadZipFile, ZIP_DEFLATED
from bindings import layout_with_values
from engine import valid_chart,inspect, export, png, clean, StableZip

FORMAT = "SlideRestore/1"
MB=1024**2
def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(data):
    return (json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()

def require(valid,msg):
    if not valid:raise ValueError(msg)

def number(x,low,high):
    return type(x) in (int,float) and low<=x<=high and math.isfinite(x)

def validate_box(b,w,h,label):
    require(isinstance(b,dict) and all(number(b.get(k),0 if k in ('x','y') else 1,
               w if k in ('x','w') else h) for k in ('x','y','w','h')),label+' 的座標或大小無效')
    require(b['x']+b['w']<=w+0.01 and b['y']+b['h']<=h+0.01,label+' 超出圖片邊界，請調整 x、y、w、h')

def validate_object(o,w,h):
    require(isinstance(o,dict),'物件必須是 JSON 物件')
    oid=o.get('id')
    require(isinstance(oid,str) and re.fullmatch('[a-zA-Z0-9_-]{1,96}',oid),'物件 ID 無效')
    validate_box(o,w,h,oid)
    for field in ('mask','crop'):
        if field in o:validate_box(o[field],w,h,oid+' '+field)
    require(o.get('kind') in ('text','picture','ellipse','rect','chart'),oid+' 物件類型錯誤')
    for k in ('color','bg'):
        require(isinstance(o.get(k),str) and re.fullmatch('#[0-9a-fA-F]{6}',o[k]),oid+' 請用 #RRGGBB 色碼')
    require(number(o.get('pad'),-10,40),oid+' 外擴值錯誤')
    if o['kind']=='text':
        for field,limit in [('text',20000),('font',120)]:
            t=o.get(field)
            require(isinstance(t,str) and t.strip() and len(t)<=limit and clean(t)==t and not re.search(r'[\r\n\t]',t),oid+' 文字或字型不可空白、換行或超長')
        require(number(o.get('pt'),1,500) and number(o.get('spacing'),-30,100)
                and type(o.get('bold')) is bool,oid+' 字級、字距或粗體格式錯誤')
        require(o.get('confidence') is None or number(o['confidence'],-1,100),oid+' 信心分數無效')
    if o['kind']=='chart' and o.get('chart') is not None:valid_chart(o['chart'])
    if o['kind'] in ('picture','chart'):require('crop' in o and 'asset' in o,oid+' 缺少裁圖資料')

def structure(layout):
    # These fields bind JSON to its source and the precomputed background.
    editable={'chart','text','x','y','w','h','font','color','pt','spacing','bold','role','confidence'}
    def static(o):return {k:v for k,v in o.items() if k not in editable}
    return [{**part,'objects':[static(o) for o in part['objects']]} for part in layout['images']]

def locked_hash(layout):
    return digest(json.dumps(structure(layout),sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())

def verify_layout(layout,info,manifest):
    require(isinstance(layout,dict) and layout.get('format')==FORMAT,'layout.json 格式或版本不符')
    require(layout.get('source_sha256')==manifest['source_sha256'],'來源 PPTX 不相符')
    require(layout.get('slide_size_emu')==info['size'] and layout.get('slides')==info['slides'],'投影片尺寸或頁面索引已變更')
    require(isinstance(layout.get('images'),list),'images 必須是陣列')
    seen=set();ids=set()
    for part in layout['images']:
        i=part['image_id']
        require(type(i) is int and 0<=i<len(info['items']) and i not in seen,'圖片編號無效或重複')
        seen.add(i)
        src=info['items'][i]
        require(part['page']==src['page'] and part['frame_emu']==src['box'],'圖片頁碼或框架不符')
        w,h=part['width_px'],part['height_px']
        require(type(w) is int and type(h) is int and 1<=w<=5200 and 1<=h<=5200,'圖片尺寸無效')
        require(isinstance(part['objects'],list) and len(part['objects'])<=20000,'物件清單無效')
        for o in part['objects']:
            validate_object(o,w,h)
            require(o['id'] not in ids,'重複的物件 ID')
            ids.add(o['id'])
    require(locked_hash(layout)==manifest['structure_sha256'],'底圖、遮罩、素材或物件順序已改變，請回到介面調整後重新匯出')

def png_size(data):
    require(data[:8]==b'\x89PNG\r\n\x1a\n' and data[12:16]==b'IHDR','PNG 資料錯誤')
    return [int.from_bytes(data[16:20],'big'),int.from_bytes(data[20:24],'big')]

def read_package(payload,override=None):
    """Never extract or execute code from a received package."""
    with ZipFile(BytesIO(payload)) as z:
        names=set(z.namelist())
        require(len(names)==len(z.infolist())<=25000 and sum(i.file_size for i in z.infolist())<=700*MB,'資料包過大或檔名重複')
        require(all(re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',n) and '..' not in n for n in names),'不支援的資料包路徑')
        def read(name,limit):
            require(name in names and z.getinfo(name).file_size<=limit*MB,'缺少檔案或超過大小限制 '+name)
            return z.read(name)
        manifest=json.loads(read('manifest.json',6))
        require(manifest['format']==FORMAT,'請選擇 SlideRestore 匯出的 Agent ZIP')
        src=read('source.pptx',150)
        require(digest(src)==manifest['source_sha256'],'來源檔案內容已改變')
        with ZipFile(BytesIO(src)) as original:info=inspect(original)
        layout=json.loads(override if override is not None else read('layout.json',50))
        verify_layout(layout,info,manifest)
        changes={}
        def asset(key):
            require(re.fullmatch(r'assets/[a-z0-9_-]+\.png',key),'圖片素材路徑錯誤')
            image=read(key,100)
            require(digest(image)==manifest['assets'][key],key+' 驗證不符')
            size=png_size(image)
            require(all(0<n<=5200 for n in size),'圖片尺寸不受支援')
            return base64.b64encode(image).decode('ascii'),size
        for part in layout['images']:
            i=part['image_id'];objs=[]
            w=part['width_px'];h=part['height_px']
            base,size=asset(part['background'])
            require(size==[w,h],'底圖尺寸不符')
            for item in part['objects']:
                o=dict(item)
                if o['kind'] in ('picture','chart'):o['data']=asset(o['asset'])[0]
                objs.append(o)
            changes[i]=dict(w=w,h=h,base=base,objects=objs)
        history=json.loads(read('ocr.json',30))
        require(isinstance(history,dict) and isinstance(history.get('images'),dict),'OCR 歷程格式無效')
    return src,info,changes,layout,manifest,history['images']

def render(src,info,changes):
    output=BytesIO()
    export(BytesIO(src),output,info,changes)
    return output.getvalue()

def stats(data):
    with ZipFile(BytesIO(data)) as z:
        require(z.testzip() is None,'輸出 PPTX 檔案損壞')
        return {n:digest(z.read(n)) for n in z.namelist()}

def main():
    p=argparse.ArgumentParser(description='SlideRestore offline Agent renderer')
    p.add_argument('package',type=Path,help='The original Agent ZIP')
    p.add_argument('output',type=Path,nargs='?',help='New .pptx output path')
    group=p.add_mutually_exclusive_group()
    group.add_argument('--data',type=Path,help='Replace text and chart values from template JSON or Markdown')
    group.add_argument('--layout',type=Path,help='External edited layout.json')
    p.add_argument('--verify',action='store_true',help='Require the same OOXML parts as the reference')
    p.add_argument('--check',action='store_true',help='Validate without writing the presentation')
    args=p.parse_args()
    try:
        require(args.package.stat().st_size<=400*MB,'ZIP 超過 400 MB')
        if args.layout:require(args.layout.stat().st_size<=50*MB,'JSON 超過 50 MB')
        if args.data:require(args.data.stat().st_size<=50*MB,'模板超過 50 MB')
        payload=args.package.read_bytes()
        override=layout_with_values(payload,args.data.read_bytes()) if args.data else (args.layout.read_bytes() if args.layout else None)
        src,info,changes,layout,meta,_=read_package(payload,override)
        output=render(src,info,changes)
        parts=stats(output);ref=meta['reference_parts']
        diff=sorted(k for k in set(parts)|set(ref) if parts.get(k)!=ref.get(k))
        report={'slides':len(info['slides']),'objects':sum(len(x['objects']) for x in changes.values()),
                'same_parts':not diff,'same_bytes':digest(output)==meta['reference_sha256'],
                'changed_parts':diff,'sha256':digest(output)}
        print(json.dumps(report,ensure_ascii=True,indent=2))
        if args.verify and diff:raise ValueError('輸出與參考版本不符，未寫入。若有意修改，請移除 --verify。')
        if not args.check:
            require(args.output is not None and args.output.suffix.lower()=='.pptx','需要新的 .pptx 輸出路徑')
            with args.output.open('xb') as f:f.write(output)
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,BadZipFile,OSError) as exc:
        p.exit(2,'SlideRestore: '+str(exc)+'\n')

if __name__=='__main__':main()

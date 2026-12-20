"""SlideRestore local, single-user desktop service. Only Python's standard library."""
import hashlib
import os, sys, secrets, subprocess, shutil, json, webbrowser, threading, re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from tempfile import TemporaryDirectory
from functools import lru_cache
from engine import inspect, export
from agent_package import package, restore_pixels,template_files
from sources import read_data
from rebuild import read_package
from runtime_support import find_tesseract, ocr_command, language_options

ROOT=Path(__file__).resolve().parent
sys.path.append(str(ROOT/'.pdf_packages'))
if sys.platform=='darwin':
    os.environ['PATH']+=':/opt/homebrew/bin:/usr/local/bin'
TESSERACT=find_tesseract()
KEY=secrets.token_urlsafe(28)
lock=threading.Lock()
source=info=None
original_bundle=None
restored={}
history={}
revision=''
example=ROOT/'examples'/'Reading.pptx'

def run(args,data=None,timeout=90):
    try:
        r=subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,
                         creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except OSError as exc:
        raise ValueError('OCR 程式無法啟動。請檢查安裝路徑或使用手動框選。') from exc
    if r.returncode:raise ValueError('OCR 無法啟動。請確認辨識引擎和語言包，亦可改用手動框選。')
    return r.stdout.decode('utf-8-sig',errors='replace')

@lru_cache(None)
def engines():
    out={}
    if sys.platform=='darwin' and shutil.which('swift'):
        out['vision']='Apple Vision 繁中與英文'
    if TESSERACT:
        try:
            out.update(language_options(run(ocr_command(TESSERACT,['--list-langs']),timeout=10)))
        except (ValueError,subprocess.TimeoutExpired):
            pass
    return out

def ocr(data,lang):
    if lang not in engines():raise ValueError('找不到對應 OCR 引擎。')
    if lang=='vision':
        return json.loads(run(['swift',str(ROOT/'Vision.swift')],data,180))
    raw=run(ocr_command(TESSERACT,['stdin','stdout','-l',lang,'--psm','11','-c','tessedit_create_tsv=1']),data)
    if not raw.startswith('level\t'):raise ValueError('OCR 未傳回位置資訊。請檢查 Tesseract 版本與語言包。')
    lines=[];key=None
    for line in raw.splitlines()[1:]:
        p=line.split('\t',11)
        if len(p)!=12:continue
        x,y,w,h=map(int,p[6:10])
        if p[0]=='1':W,H=w,h
        if p[0]!='5' or not p[-1].strip():continue
        word=p[-1].strip(); conf=float(p[10])
        if key==p[1:5] and x-last['r']<max(h,last['b']-last['y'])*1.45:
            old=last['text'][-1]
            space=' ' if x-last['r']>h*.23 or (old.isascii() and word[0].isascii() and x-last['r']>h*.09) else ''
            last['text']+=space+word
            last['y']=min(last['y'],y);last['r']=max(last['r'],x+w);last['b']=max(last['b'],y+h)
            last['confidence']=min(last['confidence'],conf)
        else:
            key=p[1:5]
            last=dict(x=x,y=y,r=x+w,b=y+h,text=word,confidence=conf)
            lines.append(last)
    return [dict(text=l['text'],confidence=l['confidence'],x=l['x']/W,y=l['y']/H,
                 w=(l['r']-l['x'])/W,h=(l['b']-l['y'])/H) for l in lines]

class Staged:
    def __contains__(self,i):return (cache/str(i)).is_file()
    def __getitem__(self,i):return json.loads((cache/str(i)).read_bytes())

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,typ='application/json',code=200):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers(); self.wfile.write(data)
    def auth(self):
        return self.headers.get('Host')==host and self.headers.get('Origin',origin)==origin
    def do_GET(self):
        if not self.auth():return self.send({},code=403)
        page={'/':'index.html','/automatic.js':'automatic.js','/bind.js':'bind.js','/digitize.js':'digitize.js','/studio.css':'studio.css','/ui.js':'ui.js','/charts.js':'charts.js','/guide.js':'guide.js','/guide.png':'SlideRestore_Guide.png','/typography.js':'typography.js','/style.css':'style.css'}.get(self.path)
        if not page:return self.send({},code=404)
        if page.endswith('.png'):return self.send((ROOT/page).read_bytes(),'image/png')
        typ={'html':'text/html','css':'text/css','js':'text/javascript'}[page.split('.')[-1]]
        self.send((ROOT/page).read_bytes().replace(b'__TOKEN__',KEY.encode()),typ+'; charset=utf-8')
    def do_POST(self):
        if not self.auth() or self.headers.get('X-Key')!=KEY:return self.send({},code=403)
        try:
            n=int(self.headers.get('Content-Length',0))
            limit={'/import':400,'/layout':50,'/package':32}.get(self.path,150)
            if not 0<=n<=limit*1024**2:raise ValueError('檔案請小於 '+str(limit)+' MB。')
            data=self.rfile.read(n)
            with lock:self.process(data)
        except (BrokenPipeError,ConnectionResetError):return
        except subprocess.TimeoutExpired:self.send({'error':'辨識逾時，請改用手動框選或縮小原圖。'},code=400)
        except Exception as e:
            msg=str(e) if isinstance(e,ValueError) else '無法處理，請檢查 PPTX 是否加密、損壞或格式不受支援。'
            self.send({'error':msg},code=400)
    def process(self,data):
        global source,info,revision,original_bundle,restored,history
        op,*args=self.path.strip('/').split('/')
        if op=='status':return self.send(engines())
        if op in ('import','layout'):
            if op=='layout' and (not original_bundle or self.headers.get('X-Doc')!=revision):
                raise ValueError('請先開啟對應的 Agent ZIP。')
            bundle=data if op=='import' else original_bundle
            try:
                base,doc,state,layout,meta,raw=read_package(bundle,data if op=='layout' else None)
            except (BadZipFile,KeyError,TypeError,IndexError,AttributeError) as exc:
                raise ValueError('Agent ZIP 或 JSON 格式不符，請使用本程式匯出的原始資料包。') from exc
            for part in layout['images']:
                i=part['image_id']
                doc['items'][i].update(objects=part['objects'],W=part['width_px'],
                      px=part['height_px']*12700/doc['items'][i]['box'][3])
            for i,part in state.items():
                for obj,shown in zip(part['objects'],doc['items'][i]['objects']):
                    if obj['kind']=='picture' and obj.get('replacement'):
                        shown['imageData']='data:image/png;base64,'+obj['data']
            source,info,restored,history=base,doc,state,raw
            original_bundle=bundle
            revision=secrets.token_hex(8)
            self.clear()
            return self.send(dict(**doc,revision=revision,sourceHash=hashlib.sha256(base).hexdigest(),project=True,sourceName=layout.get('source_name','project.pptx')))
        if op in ('open','demo'):
            if op=='demo':data=example.read_bytes()
            doc=inspect(ZipFile(BytesIO(data)))
            original_bundle=None;restored={};history={}
            source,info=data,doc;revision=secrets.token_hex(8)
            self.clear()
            return self.send(dict(**doc,revision=revision,sourceHash=hashlib.sha256(data).hexdigest(),demo=example.is_file() and data==example.read_bytes()))
        if not info or self.headers.get('X-Doc')!=revision:raise ValueError('簡報已變更，請在同一分頁重新開啟。')
        if op=='data':
            info_data=read_data(data,args[0])
            if 'binding' in info_data:
                bound=info_data['binding']
                if bound.get('format')!='SlideRestore/template-1' or bound.get('source_sha256')!=hashlib.sha256(source).hexdigest():
                    raise ValueError('來源不符。請先開啟對應的 Agent ZIP。')
            return self.send(info_data)
        if op=='axis':
            if TESSERACT and any('eng' in lang for lang in engines()):
                result=run(ocr_command(TESSERACT,['stdin','stdout','-l','eng','--psm','7','-c','tessedit_char_whitelist=0123456789.-']),data,15).strip()
                return self.send({'value':result})
            lines=ocr(data,args[0])
            return self.send({'value':lines[0]['text'] if len(lines)==1 else ''})
        if op=='scan':return self.send(ocr(data,args[0]))
        if op=='image':
            item=info['items'][int(args[0])]
            with ZipFile(BytesIO(source)) as z:return self.send(z.read(item['media']),'application/octet-stream')
        if op=='ocr':
            idx=int(args[1])
            if not 0<=idx<len(info['items']):raise ValueError('圖片編號不存在')
            rows=ocr(data,args[0])
            history[str(idx)]=dict(page=info['items'][idx]['page'],engine=args[0],units='normalized',rows=rows)
            return self.send(rows)
        if op=='review' and source==example.read_bytes():return self.send((ROOT/'examples'/'review.json').read_bytes())
        if op=='reset':self.clear();return self.send({})
        if op=='stage':
            i=int(args[0]);assert 0<=i<len(info['items'])
            if i in restored:
                payload=restore_pixels(json.loads(data),restored[i])
                data=json.dumps(payload,ensure_ascii=False).encode()
            (cache/str(i)).write_bytes(data);return self.send({})
        if op=='template':
            try:
                project=package(source,info,Staged(),history,str(json.loads(data)['name'])[:255])
                with ZipFile(BytesIO(project)) as z:
                    return self.send(z.read('template.'+('md' if args[0]=='md' else 'json')),'text/plain')
            finally:self.clear()
        if op in ('package','automatic'):
            try:
                options=json.loads(data)
                name=str(options['name'])[:255]
                review=options['issues'] if op=='automatic' else None
                if op=='automatic' and not isinstance(review,list):
                    raise ValueError('請重新產生核對清單。')
                payload=package(source,info,Staged(),history,name,review=review)
                return self.send(payload,'application/zip')
            finally:self.clear()
        if op=='save':
            dest=BytesIO()
            try:
                export(BytesIO(source),dest,info,Staged())
                return self.send(dest.getvalue(),'application/vnd.openxmlformats-officedocument.presentationml.presentation')
            finally:self.clear()
        self.send({},code=404)
    def clear(self):
        for f in cache.iterdir():f.unlink()

if __name__=='__main__':
    if '--check' in sys.argv:
        import unittest
        print('Python',sys.version.split()[0],sys.executable)
        print('Tesseract',TESSERACT or '未找到，手動模式仍可用')
        found=engines()
        print('OCR',', '.join(found.values()) or '未偵測到可用引擎')
        if 'vision' not in found and 'chi_tra' not in found:
            print('自動辨識繁中需要 Tesseract 和 chi_tra.traineddata，請參閱 README.md。')
        results=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(str(ROOT/'tests')))
        print('基本檢查通過。可開啟程式。' if results.wasSuccessful() else '檢查失敗，請重新解壓完整資料夾。')
        sys.exit(0 if results.wasSuccessful() else 1)
    with TemporaryDirectory(prefix='SlideRestore-') as tmp,ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        cache=Path(tmp)
        host='127.0.0.1:'+str(server.server_port)
        origin='http://'+host
        print('SlideRestore  '+origin+'   停止請按 Ctrl+C',flush=True)
        if '--no-browser' not in sys.argv:threading.Timer(.45,lambda:webbrowser.open(origin)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:pass

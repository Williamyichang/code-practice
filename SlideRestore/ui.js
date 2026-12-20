'use strict';
const $=id=>document.getElementById(id), key=document.querySelector('meta[name=token]').content;
const cv=$('screen'), ctx=cv.getContext('2d'), names={chart:'圖表',text:'文字',rect:'矩形',ellipse:'橢圓',picture:'圖片'};
let doc,cur,raw,selected,mode='move',view='orig',drag,dirty=false,stop=false,filename,demo=false,urls=[];
let defaultFont=/Mac/.test(navigator.platform)?'PingFang TC':/Win/.test(navigator.platform)?'Microsoft JhengHei':'Noto Sans CJK TC';
const clamp=(x,l,h)=>Math.max(l,Math.min(x,h)), tip=s=>$('tip').textContent=s;
const delay=()=>new Promise(r=>setTimeout(r,10));
const isText=o=>o.kind==='text';
async function request(path,body='',binary=false){
 const r=await fetch('/'+path,{method:'POST',headers:{'X-Key':key,'X-Doc':doc?.revision||''},body});
 if(!r.ok)throw Error((await r.json()).error||'無法執行這項操作。');
 return binary?r.blob():r.json();
}
async function busy(label,fn){
 if(!$('busy').hidden)return;
 $('progress').textContent=label;$('busy').hidden=false;stop=false;
 try{await fn()}catch(e){tip(e.message);alert(e.message)}finally{$('busy').hidden=true;$('cancel').hidden=true}
}
function canvas(w,h){let c=document.createElement('canvas');c.width=w;c.height=h;return c}
function png(c){return new Promise((res,rej)=>c.toBlob(b=>b?res(b):rej(Error('無法建立圖片。'))))}
async function load(item){
 if(!item.url){item.url=URL.createObjectURL(await request('image/'+item.id,'',true));urls.push(item.url)}
 const img=new Image();await new Promise((res,rej)=>{img.onload=res;img.onerror=()=>rej(Error('圖片解碼失敗。'));img.src=item.url});
 const [l,t,r,b]=item.crop,W=img.naturalWidth,H=img.naturalHeight;
 const sw=W*(1-l-r),sh=H*(1-b-t),factor=Math.min(1,5200/Math.max(sw,sh),Math.sqrt(12000000/(sw*sh)));
 const c=canvas(Math.max(1,Math.round(sw*factor)),Math.max(1,Math.round(sh*factor)));
 c.getContext('2d',{willReadFrequently:true}).drawImage(img,l*W,t*H,sw,sh,0,0,c.width,c.height);
 item.W=c.width;item.px=c.height*12700/item.box[3];item.down=factor<1;
 return c;
}
function sidebar(){
 let pages=$('pages');pages.textContent='';$('count').textContent=doc.slides.length;
 for(let s of doc.slides){
  const list=s.ids.length?s.ids:[null];
  for(let id of list){
   let item=doc.items[id],btn=document.createElement('button');btn.className='thumb';btn.id='page'+(item?id:'s'+s.page);
   if(item?.url){let img=new Image();img.src=item.url;btn.append(img)}
   btn.append('第 '+s.page+' 頁'+(list.length>1?' · 圖 '+(list.indexOf(id)+1):''));
   let desc=document.createElement('small');
   desc.textContent=item?(item.objects.length?item.objects.length+' 個新物件':item.bg?'背景圖片':item.area>=.95?'整頁圖片':'圖片佔 '+Math.round(100*item.area)+'%'):(s.native||s.charts?'含原生物件':'保留原頁');
   if(s.skipped)desc.textContent+=' · 略過 '+s.skipped+' 圖';
   btn.append(desc);btn.onclick=()=>busy('載入圖片',()=>show(item,s));pages.append(btn);
  }
 }
}
async function show(item,s){
 let next=item?await load(item):null;
 cur=item;selected=null;raw=next;drag=null;
 $('compare').disabled=!cur;if(!cur)setCompare(false);
 $('empty').hidden=!!item;$('stage').hidden=!item;
 $('review').hidden=!demo;
 for(let b of document.querySelectorAll('#modes button,#views button,#rects,#clear,#zoom,#review'))b.disabled=!item;
 $('read').disabled=!item||!$('engine').value;
 $('batch').disabled=!$('engine').value||!doc.items.some(i=>i.area>=.70);
 $('zoom').value=1;$('stage').style.width='100%';
 sidebar();$('page'+(item?item.id:'s'+s.page))?.classList.add('selected');
 $('styles').hidden=!item;
 if(!item){
  $('empty').textContent='這一頁沒有可拆解的普通點陣圖片。匯出時保留原始投影片。';
  $('size').textContent='';tip('原生文字、圖表和群組物件請在 PowerPoint 內直接編輯。');sync();return;
 }
 cv.width=raw.width;cv.height=raw.height;
 $('size').textContent=raw.width+' × '+raw.height+' px'+(item.down?'  已縮圖':'');
 mode='move';view=item.objects.length?'edit':'orig';sync();if(!$('originalPane').hidden||!mainView.classList.contains('simple'))setCompare(true);
 tip(item.objects.length?'點選物件進行校對，雙擊圖表可修改數據。':(s.native||s.charts?'此處僅顯示選中圖片。頁面上的原生物件會保留在輸出檔。':'點選「辨識本圖」或選擇文字工具後，拖曳框住整行原字。'));
}
async function openDoc(f,layout=false){
 const pack=f&&/\.zip$/i.test(f.name);
 if(f&&!layout&&!pack&&!/\.pptx$/i.test(f.name))throw Error('請選擇 PPTX 或已匯出的模板 ZIP。');
 if(f&&(!/\.(pptx|zip|json)$/i.test(f.name)||f.size>(pack?400:layout?50:150)*1024**2))
   throw Error('請選擇 PPTX（150 MB 以內）、Agent ZIP（400 MB 以內）或相符的 JSON（50 MB 以內）。');
 if(dirty&&!confirm('載入檔案會取代目前修改，確定繼續？'))return;
 const next=await request(layout?'layout':pack?'import':f?'open':'demo',f||'');
 urls.forEach(u=>URL.revokeObjectURL(u));urls=[];doc=next;dirty=layout;
 filename=doc.project?String(doc.sourceName).split(/[\\/]/).pop().replace(/[<>:"|?*]/g,'_'):f?f.name:'Reading.pptx';
 demo=!!doc.demo;$('fileName').textContent=filename;
 initWorkspace();reveal();$('agentBox').hidden=!doc.project;
 for(let i of doc.items){i.objects=i.objects||[];i.undo=[]}
 let first=doc.slides.find(s=>s.ids.length)||doc.slides[0];
 const full=$('full').checked&&!doc.project;
 try{await show(doc.items[first.ids[0]],first)}
 catch(error){
  if(!full||demo)throw error;
  // Let the batch process subsequent pages even if the first picture cannot decode.
  await show(null,first)
 }
 if(!doc.project){
  if(demo){await applyReview();dirty=false}else await autoConvert(full);
  if(full&&!stop)await finishAutomatic();
 }
 if(doc.project)tip('已載入 '+doc.slides.length+' 頁、'+doc.items.reduce((n,i)=>n+i.objects.length,0)+' 個重建物件。可直接匯出 PPTX。');
}
function sizeLabel(){
 $('num').textContent=cur?.objects.length||0;
 $('save').disabled=!doc.items.some(i=>i.objects.length)&&!doc.project&&!doc.slides.some(s=>s.native||s.charts);
 $('undo').disabled=!cur?.undo.length;
 if(cur)$('page'+cur.id).querySelector('small').textContent=cur.objects.length?cur.objects.length+' 個新物件':'尚未拆解';
}
function snapshot(item=cur){
 item.undo.push(JSON.stringify(item.objects));if(item.undo.length>24)item.undo.shift();dirty=true;
}
function rect(o){return {x:o.x,y:o.y,w:o.w,h:o.h}}
function patch(c,o){
 const b=o.mask,p=o.pad;
 if(!b)return;
 let x=Math.floor(b.x-p),y=Math.floor(b.y-p),w=Math.ceil(b.x+b.w+p)-x,h=Math.ceil(b.y+b.h+p)-y;
 if(w<=0||h<=0)return;
 c.fillStyle=o.bg;c.fillRect(x,y,w,h)
}
function cut(src,b){
 let c=canvas(Math.max(1,Math.round(b.w)),Math.max(1,Math.round(b.h)));
 c.getContext('2d').drawImage(src,b.x,b.y,b.w,b.h,0,0,c.width,c.height);return c
}
function typeface(c,o,px){c.font=(o.bold?'700 ':'400 ')+o.pt*px+'px "' +o.font.replace(/["\\]/g,'')+'", sans-serif';if('letterSpacing' in c)c.letterSpacing=o.spacing*px+'px'}
function drawObject(c,o,src,px){
 c.fillStyle=o.color;
 if(isText(o)){
  typeface(c,o,px);c.textBaseline='alphabetic';
  const m=c.measureText(o.text),y=o.y+o.h/2+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2;
  c.fillText(o.text,o.x,y)
 }else if(isGraph(o)&&o.chart)chartCanvas(c,o);
 else if(o.kind==='picture'||isGraph(o)){
  let im=replacement(o);if(im&&im.complete&&im.naturalWidth){c.drawImage(im,o.x,o.y,o.w,o.h);return}
  let b=o.crop;c.drawImage(src,b.x,b.y,b.w,b.h,o.x,o.y,o.w,o.h)
 }else if(o.kind==='ellipse'){c.beginPath();c.ellipse(o.x+o.w/2,o.y+o.h/2,o.w/2,o.h/2,0,0,Math.PI*2);c.fill()}
 else c.fillRect(o.x,o.y,o.w,o.h)
}
function outline(o,col,style=false){
 let k=cv.width/(cv.clientWidth||cv.width);ctx.save();ctx.lineWidth=1.6*k;ctx.strokeStyle=col;
 if(style)ctx.setLineDash([4*k,4*k]);ctx.strokeRect(o.x,o.y,o.w,o.h);
 if(!style){ctx.fillStyle=col;ctx.fillRect(o.x+o.w-4*k,o.y+o.h-4*k,8*k,8*k)}
 ctx.restore()
}
function draw(){
 if(!cur)return;
 fitPage();ctx.clearRect(0,0,cv.width,cv.height);ctx.drawImage(raw,0,0);
 if(view!=='orig')for(let o of [...cur.objects].reverse())patch(ctx,o);
 if(view==='edit')for(let o of cur.objects)drawObject(ctx,o,raw,cur.px);
 if(selected&&view==='edit')outline(selected,'#6150fa');
 if(selected?.mask&&view==='base')outline(selected.mask,'#d57414',true);
 if(drag?.box)outline(drag.box,'#6555ff',true);
}
function sync(){
 sizeLabel();refreshCoach();
 for(let b of document.querySelectorAll('[data-mode]'))b.classList.toggle('selected',b.dataset.mode===mode);
 for(let b of document.querySelectorAll('[data-view]'))b.classList.toggle('selected',b.dataset.view===view);
 cv.style.cursor=mode==='move'?'default':'crosshair';
 $('details').hidden=!selected;
 $('inspector').classList.toggle('active',!!selected);
 if(selected){
  $('role').value=selected.role||'custom';
  $('textTools').hidden=!isText(selected);$('ink').hidden=selected.kind==='picture'||isGraph(selected);
  $('changeChart').hidden=$('chartNote').hidden=!isGraph(selected);
  if(isGraph(selected))$('chartNote').textContent=graphTitle(selected)+(selected.chart?.source==='estimated'?'（推估）':'');
  $('which').textContent=names[selected.kind]+(selected.confidence!=null?' · OCR '+Math.round(selected.confidence)+'%':'');
  for(let k of fields)$(k).value=selected[k==='content'?'text':k]??'';
  $('bold').checked=!!selected.bold
 }
 layers();draw()
}
function layers(){
 $('layers').textContent='';
 if(!cur?.objects.length){let s=document.createElement('small');s.textContent='辨識後可在這裡選取並校對文字。';$('layers').append(s);return}
 for(let o of cur.objects){
  let b=document.createElement('button'),v=document.createElement('span');
  v.textContent=isText(o)?o.text:isGraph(o)?graphTitle(o):names[o.kind];b.title=v.textContent;b.append(isText(o)?'T':'◇',v);
  if(isGraph(o)&&flagged(o,cur)){let e=document.createElement('em');e.textContent=o.chart?'推估':'待補';b.append(e)}else if(checkWidth(o,cur)){let e=document.createElement('em');e.textContent='超寬';b.append(e)}else if(o.confidence!=null&&o.confidence<80){let e=document.createElement('em');e.textContent='待核';b.append(e)}
  if(o===selected)b.classList.add('selected');
  b.onclick=()=>select(o);$('layers').append(b)
 }
}
function select(o){selected=o;mode='move';view='edit';sync();$('inspector').scrollTop=0}
function sample(src,b){
 let c=src.getContext('2d'),w=src.width,h=src.height;
 let x=clamp(Math.floor(b.x),0,w-1),y=clamp(Math.floor(b.y),0,h-1);
 let a=clamp(Math.ceil(b.x+b.w),x+1,w),d=clamp(Math.ceil(b.y+b.h),y+1,h);
 const l=Math.max(0,x-3),t=Math.max(0,y-3),r=Math.min(w,a+3),bt=Math.min(h,d+3);
 const arr=c.getImageData(l,t,r-l,bt-t).data;
 const outside=new Map(),inside=new Map();
 const step=Math.max(1,Math.floor(Math.sqrt(b.w*b.h/70000)));
 for(let j=t;j<bt;j++)for(let i=l;i<r;i++){
  const ext=i<x||i>=a||j<y||j>=d;if(!ext&&(i%step||j%step))continue;
  const k=((j-t)*(r-l)+i-l)*4,code=arr[k+3]<100?16777215:(arr[k]<<16)+(arr[k+1]<<8)+arr[k+2];
  const m=ext?outside:inside;m.set(code,(m.get(code)||0)+1)
 }
 const top=m=>Array.from(m).sort((a,b)=>b[1]-a[1]),hex=v=>'#'+v.toString(16).padStart(6,'0');
 const bg=top(outside)[0]?.[0]??16777215,colors=top(inside);
 const dist=n=>[0,8,16].reduce((d,s)=>d+Math.abs(((n>>s)&255)-((bg>>s)&255)),0);
 let ink=colors.slice(0,100).sort((a,b)=>dist(b[0])*Math.sqrt(b[1])-dist(a[0])*Math.sqrt(a[1]))[0]?.[0]??0;
 return {bg:hex(bg),ink:hex(dist(ink)>25?ink:0),fill:hex(colors[0]?.[0]??ink)}
}
function fit(o,item=cur){
 typeface(ctx,{...o,pt:100,spacing:0},1);
 let m=ctx.measureText(o.text),factor=o.w*100/(m.width||100);
 o.pt=clamp(Math.round(2*Math.min(factor,o.h*1.55)/item.px)/2,1,500);o.spacing=0
}
function make(src,kind,b,item,text='輸入文字'){
 let s=sample(src,b),o={...rect(b),kind,mask:rect(b),color:kind==='text'?s.ink:s.fill,bg:s.bg,pad:kind==='text'?2:0};
 if(isText(o)){Object.assign(o,{font:globalFamily(),text,bold:false,role:'custom'});fit(o,item)}
 if(kind==='picture'||kind==='chart')o.crop=rect(b);
 return o
}
function point(e){
 let b=cv.getBoundingClientRect();return {x:clamp(Math.round((e.clientX-b.left)*cv.width/b.width),0,cv.width),y:clamp(Math.round((e.clientY-b.top)*cv.height/b.height),0,cv.height)}
}
cv.onpointerdown=e=>{
 if(!cur||e.button!==0)return;
 let p=point(e);cv.setPointerCapture(e.pointerId);
 if(mode==='move'){
  if(view!=='edit')return;
  let k=7*cv.width/cv.clientWidth;
  let resize=selected&&Math.abs(p.x-selected.x-selected.w)<k&&Math.abs(p.y-selected.y-selected.h)<k;
  let o=resize?selected:[...cur.objects].reverse().find(b=>p.x>=b.x&&p.y>=b.y&&p.x<=b.x+b.w&&p.y<=b.y+b.h);
  select(o);if(o)drag={p,start:rect(o),resize};
 }else drag={p,box:{...p,w:0,h:0}};
};
cv.onpointermove=e=>{
 if(!drag)return;
 let p=point(e),dx=p.x-drag.p.x,dy=p.y-drag.p.y;
 if(drag.box)drag.box={x:Math.min(p.x,drag.p.x),y:Math.min(p.y,drag.p.y),w:Math.abs(dx),h:Math.abs(dy)};
 else{
  if(!drag.moved){snapshot();drag.moved=true}
  let b=drag.start;
  if(drag.resize){selected.w=clamp(b.w+dx,1,cv.width-b.x);selected.h=clamp(b.h+dy,1,cv.height-b.y)}
  else{selected.x=clamp(b.x+dx,0,cv.width-b.w);selected.y=clamp(b.y+dy,0,cv.height-b.h)}
 }
 draw()
};
cv.onpointerup=e=>{
 if(!drag)return;
 let b=drag.box;drag=null;
 if(b&&b.w>=3&&b.h>=3){
  let o=make(raw,mode,b,cur);if(isGraph(o)){editGraph(o);return}snapshot();
  if(isText(o)){styleRow(o,guessRole(o,cur,raw));cur.objects.push(o)}else cur.objects.unshift(o);
  select(o);
  if(isText(o)){$('content').focus();$('content').select()}
  tip('拖動物件可移位，右下角可調整外框。清除範圍固定在原圖位置。');
 }else sync()
};
cv.onpointercancel=()=>{drag=null;sync()};
const fields=['content','font','pt','spacing','color','bg','pad','x','y','w','h'];
for(let field of [...fields,'bold']){
 const el=$(field);
 el.onfocus=()=>{el.dataset.saved=''};
 el.oninput=()=>{
  if(!selected)return;
  if(!el.dataset.saved){snapshot();el.dataset.saved='yes'}
  let v=el.value;
  if(el.type==='number'){
   if(!v)return;
   v=clamp(+v,el.min?+el.min:0,el.max?+el.max:((field==='x'||field==='w')?cv.width:cv.height))
  }
  selected[field==='content'?'text':field]=field==='bold'?el.checked:v;
  if(['x','w','h','y'].includes(field)){
   selected.w=Math.min(selected.w,cv.width);selected.h=Math.min(selected.h,cv.height);
   selected.x=Math.min(selected.x,cv.width-selected.w);selected.y=Math.min(selected.y,cv.height-selected.h)
  }
  if(field==='content')selected.confidence=null;if(['font','pt','bold','spacing'].includes(field))selected.role='custom';
  if(field!=='pad'&&field!=='bg')view='edit';
  sizeLabel();layers();draw()
 };
 el.onchange=()=>{el.dataset.saved='';sync()}
}
$('fit').onclick=()=>{snapshot();fit(selected);selected.role='custom';sync()};
$('mask').onclick=()=>{snapshot();selected.mask=rect(selected);selected.bg=sample(raw,selected).bg;view='base';sync();tip('已將清除區域改為目前外框。可按復原，或切回編輯預覽。')};
$('del').onclick=()=>{snapshot();cur.objects.splice(cur.objects.indexOf(selected),1);select(null)};
$('clear').onclick=()=>{if(cur.objects.length){snapshot();cur.objects=[];select(null);tip('本圖已還原，可按復原找回。')}};
$('undo').onclick=()=>{if(cur?.undo.length){cur.objects=JSON.parse(cur.undo.pop());select(null);dirty=true;tip('已復原目前圖片的上一步操作。')}};
for(let b of document.querySelectorAll('[data-view]'))b.onclick=()=>{if(b.dataset.view!=='edit')setCompare(false);view=b.dataset.view;mode='move';sync();tip(view==='base'?'檢查是否有殘字或誤刪，選取物件後可調整底色與外擴範圍。':view==='edit'?'點選物件修改。預覽受電腦字型影響，請以匯出的 PowerPoint 為準。':'這是原圖，選取工具後拖曳框住目標。')};
for(let b of document.querySelectorAll('[data-mode]'))b.onclick=()=>{if(b.dataset.mode!=='move')setCompare(false);mode=b.dataset.mode;view=mode==='move'?'edit':'orig';selected=null;sync();tip(mode==='chart'?'在原圖拖曳框住完整圖表，包含座標軸和數值標籤，再貼上 Excel 數據。':mode==='move'?'點選或拖動物件。':'在原圖拖曳框住'+names[mode]+'。原位置會以周圍的主要顏色修補。')};
$('zoom').onchange=()=>{setCompare(false);$('stage').style.width=+$('zoom').value*100+'%'};
// Find solid rectangular components without a computer-vision dependency.
// Exclude large panels, textured regions, and blank areas containing unconverted text.
function rectangles(src,objects){
 let w=src.width,h=src.height,c=canvas(w,h),g=c.getContext('2d',{willReadFrequently:true});
 g.drawImage(src,0,0);for(let o of objects.filter(isText))patch(g,o);
 let data=g.getImageData(0,0,w,h).data,words=new Uint32Array(data.buffer),seen=new Uint8Array(w*h),stack=new Int32Array(w*h),found=[];
 for(let start=0;start<words.length;start++){
  if(seen[start])continue;
  let value=words[start],i=4*start;
  if(data[i+3]<245||Math.min(data[i],data[i+1],data[i+2])>233)continue;
  let l=w,r=0,t=h,b=0,n=0,sp=1;stack[0]=start;seen[start]=1;
  while(sp){
   let p=stack[--sp],x=p%w,y=(p/w)|0;n++;
   if(x<l)l=x;if(x>r)r=x;if(y<t)t=y;if(y>b)b=y;
   if(x>0)push(p-1);if(x<w-1)push(p+1);if(y)push(p-w);if(y<h-1)push(p+w)
  }
  function push(p){if(!seen[p]&&words[p]===value){stack[sp++]=p;seen[p]=1}}
  let box={x:l,y:t,w:r-l+1,h:b-t+1};
  if(n<Math.max(240,w*h*.0009)||n>w*h*.12||box.w<16||box.h<10||n<box.w*box.h*.9996||l===0||t===0||r===w-1||b===h-1)continue;
  if(objects.some(o=>!isText(o)&&((o.mask&&Math.abs(o.mask.x-l)<4&&Math.abs(o.mask.y-t)<4)||(isGraph(o)&&inside(box,o.crop)))))continue;
  let obj=make(c,'rect',box,cur);if(n<box.w*box.h)obj.pad=1;if(obj.color!==obj.bg)found.push(obj);
  if(found.length===100)break;
 }
 return found
}
$('rects').onclick=()=>busy('檢查純色矩形',async()=>{
 await delay();let found=rectangles(raw,cur.objects);
 if(found.length){snapshot();cur.objects.unshift(...found);select(null)}
 tip('找到 '+found.length+' 個純色矩形。請檢查底圖，移除誤判物件。含字方框請先完成文字校對。')
});
async function recognize(item,src){
 const scale=Math.min(2,Math.max(1,2200/src.width),4000/Math.max(src.width,src.height));
 const c=canvas(Math.round(src.width*scale)||1,Math.round(src.height*scale)||1),g=c.getContext('2d');
 g.fillStyle='white';g.fillRect(0,0,c.width,c.height);g.drawImage(src,0,0,c.width,c.height);
 const rows=await request('ocr/'+$('engine').value+'/'+item.id,await png(c),false);
 const texts=[];
 for(let row of rows){
  const b={x:Math.round(row.x*src.width),y:Math.round(row.y*src.height),w:Math.round(row.w*src.width),h:Math.round(row.h*src.height)};
  if(b.w<2||b.h<3||!row.text.trim()||b.h>src.height*.45)continue;
  b.w=Math.min(b.w,src.width-b.x);b.h=Math.min(b.h,src.height-b.y);
  if(b.w<2||b.h<3||item.objects.some(o=>isGraph(o)&&inside(b,o.crop)))continue;
  const o=make(src,'text',b,item,cjkSpacing(row.text));
  if(/^[><《》‹›«»→➜]+$/.test(o.text)||(!/[0-9a-zA-Z\u3400-\u9fff]/.test(o.text)&&row.confidence<70))continue;
  const m=inkMetrics(src,o);
  if(row.confidence<65&&b.w<1.6*b.h&&o.text.length<3&&!/^\d+$/.test(o.text))continue;
  if(row.confidence<65&&b.w>m.height*1.8*o.text.length)continue;
  if(row.confidence<80&&m.height<b.h*.52&&o.text.length<=2&&b.w<2*m.height)continue;
  o.y=Math.round(m.mid-m.height/2);o.h=m.height;o.mask.y=o.y;o.mask.h=m.height;
  styleRow(o,guessRole(o,item,src));o.confidence=row.confidence;texts.push(o)
 }
 if(!texts.length)return 0;
 snapshot(item);item.objects=[...item.objects.filter(o=>!isText(o)),...texts];return texts.length
}
$('read').onclick=()=>busy('在本機辨識文字',async()=>{
 if(cur.objects.some(isText)&&!confirm('重新辨識會替換本圖的文字校對結果。是否繼續？'))return;
 let n=await recognize(cur,raw);select(null);
 tip(n?'辨識到 '+n+' 行。請核對文字與位置，移除誤判，手動框選漏掉的文字。':'未辨識到文字，已保留原樣。可改用文字工具手動框選。')
});
$('cancel').onclick=()=>{stop=true};
$('batch').onclick=()=>busy('批次作業',async()=>{
 let items=doc.items.filter(i=>i.area>=.7&&!i.objects.length);
 if(!items.length){tip('沒有未處理且佔頁面 70% 以上的圖片。');return}
 if(!confirm('即將辨識 '+items.length+' 張未編輯的大圖。請在匯出前校對每一頁。'))return;
 $('cancel').hidden=false;let done=0,n=0,failed=[];
 for(let i of items){
  if(stop)break;$('progress').textContent='辨識中 '+(++done)+' / '+items.length;
  try{n+=await recognize(i,i===cur?raw:await load(i))}catch(e){failed.push(i.page)}
 }
 await show(cur,doc.slides[(cur?.page||1)-1]);tip('已處理 '+done+' 張圖，共 '+n+' 行。'+(failed.length?'未成功的頁碼 '+failed.join('、'):'請逐頁校對。'))
});
$('review').onclick=()=>busy('載入人工校對資料',applyReview);
async function applyReview(){
 if(cur.objects.length&&!confirm('將以範例的人工校對結果替換目前物件，確定繼續？'))return;
 let rows=await request('review');snapshot();cur.objects=[];
 for(let [x,y,w,h,text,pt,bold,color,bg,spacing=0] of rows){
  let b={x,y,w,h};let o=make(raw,'text',b,cur,text);
  let role=({28:'title',35:'metric',17:bold?'section':'body',14:'label',10:'note'})[pt]||'custom';
  Object.assign(o,{pt,bold:!!bold,role,color,bg,spacing,pad:1,font:globalFamily()});cur.objects.push(o)
 }
 let boxes=rectangles(raw,cur.objects);cur.objects.unshift(...boxes);demoChart();select(null);
 tip('範例已套用人工校對資料。點一下標題試著改字，或雙擊右側折線圖更改數據。')
}
$('save').onclick=()=>saveFile(false);
$('package').onclick=()=>saveFile(true);
$('getMd').onclick=()=>saveFile(true,'md');
$('getJson').onclick=()=>saveFile(true,'json');
$('copyMd').onclick=()=>saveFile(true,'md',true);
async function stageObjects(pack){
 let n=0,items=doc.items.filter(i=>i.objects.length);
 await request('reset');
 for(let i of items){
  $('progress').textContent='重建圖片與物件 '+(++n)+' / '+items.length;
  let src=i===cur?raw:await load(i),c=canvas(src.width,src.height),g=c.getContext('2d');g.drawImage(src,0,0);
  let objects=[];for(let o of [...i.objects].reverse())patch(g,o);
  for(let o of i.objects){
   if(!o.id)o.id='obj_'+Array.from(crypto.getRandomValues(new Uint8Array(10)),v=>v.toString(16).padStart(2,'0')).join('');
   let obj={...o};
   if(isText(obj)&&!obj.text.trim())throw Error('第 '+i.page+' 頁有空白文字，請填入內容或移除該物件。');
   if(obj.kind==='picture'||isGraph(obj))obj.data=o.imageData||cut(src,o.crop).toDataURL();
   delete obj.imageData;
   objects.push(obj)
  }
  await request('stage/'+i.id,JSON.stringify({w:src.width,h:src.height,base:c.toDataURL(),original:pack?src.toDataURL():undefined,objects}))
 }
 return items
}
function saveFile(pack,format='',copy=false){return busy(pack?'建立 Agent 重建包':'建立 PowerPoint',async()=>{
 const items=await stageObjects(pack);
 let file=await request(format?'template/'+format:pack?'package':'save',pack?JSON.stringify({name:filename}):'',true);
 if(copy){
  $('prompt').value=await file.text();
  try{await navigator.clipboard.writeText($('prompt').value);$('done').textContent='已複製 Markdown，可貼給 Agent。'}
  catch(e){$('prompt').hidden=false;$('prompt').select();$('done').textContent='請複製下方已選取的模板。'}
  return
 }
 let a=document.createElement('a');a.href=URL.createObjectURL(file);
 a.download=filename.replace(/\.pptx$/i,'')+(format?'_template.'+format:pack?'_agent.zip':'_editable.pptx');document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
 if(format){$('done').textContent='已產生 '+a.download+'，請一起保存原 Agent ZIP。';return}
 if(pack)dirty=false;
 $('done').textContent='已產生 '+a.download+'。'+(pack?'可再按「複製 Agent 指令」。':'請至下載資料夾開啟。');
 tip('已產生 '+a.download+'，共 '+items.reduce((s,i)=>s+i.objects.length,0)+' 個新物件。'+(pack?'請將 ZIP 交給可信任的 Agent，依 AGENT.md 重建。':'請在 PowerPoint 檢查字型與位置。'))
})}
$('jsonBtn').onclick=()=>$('jsonFile').click();
$('jsonFile').onchange=()=>{let file=$('jsonFile').files[0];$('jsonFile').value='';if(file)busy('讀取版面資料',()=>openDoc(file,true))};
$('open').onclick=()=>$('file').click();
$('file').onchange=()=>{let f=$('file').files[0];$('file').value='';if(f)busy('讀取簡報',()=>openDoc(f))};
$('demo').onclick=()=>busy('載入圖片式範例',()=>openDoc());
window.ondragover=e=>e.preventDefault();
window.ondrop=e=>{e.preventDefault();$('drop').classList.remove('over');if(activeModal||!$('busy').hidden)return;let f=e.dataTransfer.files[0];if(f&&doc&&!/\.(pptx|zip)$/i.test(f.name)){dataStart();receive(f)}else if(f)busy('讀取簡報',()=>openDoc(f))};
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}};
window.onkeydown=e=>{
 if(!cur||!$('busy').hidden||e.target.matches('input,select,textarea'))return;
 if((e.ctrlKey||e.metaKey)&&e.key==='z'){e.preventDefault();$('undo').click()}
 if(e.key==='Escape')select(null);
 if(selected&&['Delete','Backspace'].includes(e.key))$('del').click();
 if(selected&&e.key.startsWith('Arrow')){
  e.preventDefault();snapshot();let a=e.shiftKey?10:1;
  selected.x=clamp(selected.x+a*((e.key==='ArrowRight')-(e.key==='ArrowLeft')),0,cv.width-selected.w);
  selected.y=clamp(selected.y+a*((e.key==='ArrowDown')-(e.key==='ArrowUp')),0,cv.height-selected.h);sync()
 }
};
function warn(){
 const lang=$('engine').value;
 if(/Win/.test(navigator.platform)&&(!lang||lang==='eng')){
  $('warning').textContent=(lang?'目前只辨識英文。':'目前為手動模式。')+'繁中辨識需安裝 Tesseract 和 chi_tra 語言包。可執行 Check_Windows.bat 檢查。';
  return
 }
 $('warning').textContent=!lang?'未偵測到 OCR。仍可手動框選或載入校對範例。':lang==='eng'?'目前只辨識英文。繁中請安裝 chi_tra 語言包，或使用手動框選。':'辨識後請核對文字。批次只處理佔頁面 70% 以上且尚未編輯的圖片。'
}
$('engine').onchange=warn;
$('which').onclick=()=>select(null);
initFonts();
busy('啟動本機工作區',async()=>{
 let engines=await request('status');
 for(let [v,t] of Object.entries(engines))$('engine').add(new Option(t,v));
 if(!$('engine').length)$('engine').add(new Option('手動框選模式',''));
 warn();welcomeStatus()
});

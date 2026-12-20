'use strict';
const mainView=document.querySelector('main');
let incoming=null,fieldsList=[],proposals=[],importSerial=0;
const imagesByData=new Map();
function setMode(simple){
 mainView.classList.toggle('simple',simple);
 $('basic').classList.toggle('selected',simple);$('advanced').classList.toggle('selected',!simple);
 if(simple&&view==='base'){view='edit';draw()}
 setCompare(!simple&&!!cur)
}
function setCompare(yes){
 $('originalPane').hidden=!yes;$('work').classList.toggle('dual',yes);
 $('compare').classList.toggle('selected',yes);$('compare').textContent=yes?'單張檢視':'左右對照';
 if(yes&&cur){
  let before=$('originalCanvas');before.width=raw.width;before.height=raw.height;
  before.getContext('2d').drawImage(raw,0,0);view='edit';mode='move';
  $('zoom').value='1';$('stage').style.width='100%';sync()
 }
 if(cur)draw()
}
$('basic').onclick=()=>setMode(true);$('advanced').onclick=()=>setMode(false);
$('compare').onclick=()=>setCompare($('originalPane').hidden);
$('resume').onclick=()=>$('file').click();
function initWorkspace(){
 document.body.classList.remove('homepage');
 mainView.classList.toggle('many',doc.slides.length>1||doc.items.length>1);
 $('tryData').hidden=!demo;
 mainView.classList.add('simple');$('basic').classList.add('selected');$('advanced').classList.remove('selected');
 setCompare(false);imagesByData.clear();incoming=null;proposals=[];
}
function replacement(o){
 if(!o.imageData)return;
 if(!imagesByData.has(o.imageData)){
  let im=new Image();imagesByData.set(o.imageData,im);im.onload=draw;im.src=o.imageData
 }
 return imagesByData.get(o.imageData)
}
function readable(o){
 return isText(o)?o.text:isGraph(o)?graphTitle(o):'圖片 '+Math.round(o.w)+' × '+Math.round(o.h)
}
function listFields(){
 fieldsList=[];
 for(let item of doc.items)for(let o of item.objects){
  if(!isText(o)&&!isGraph(o)&&o.kind!=='picture')continue;
  fieldsList.push({item,o,label:'第 '+item.page+' 頁 · '+readable(o).slice(0,50)})
 }
}
function message(msg=''){
 $('mapError').textContent=msg;$('commitData').disabled=!proposals.length;
 $('commitData').textContent=proposals.length?'套用 '+proposals.length+' 個變更':'套用資料'
}
function dom(parent,tag,txt,cls){
 let e=document.createElement(tag);e.textContent=txt;if(cls)e.className=cls;parent.append(e);return e
}
function resetMap(){
 $('mapping').textContent='';proposals=[];message()
}
function dataStart(){
 if(!doc)return;
 importSerial++;incoming=null;resetMap();listFields();
 $('paste').value='';$('dataName').textContent='Excel、CSV、Word、PDF、JSON、Markdown 或圖片';
 $('sourcePic').hidden=true;$('sheets').hidden=true;$('destination').hidden=true;
 dom($('mapping'),'small','選擇資料後會在這裡顯示原內容和替換結果。');
 showModal('dataPanel')
}
$('bind').onclick=$('quickData').onclick=dataStart;
$('loadData').onclick=()=>$('sourceFile').click();
$('sourceFile').onchange=()=>{let f=$('sourceFile').files[0];$('sourceFile').value='';if(f)receive(f)};
$('readPaste').onclick=()=>receive(new File([$('paste').value],'貼上內容.txt'));
$('paste').oninput=()=>{importSerial++;resetMap();$('sheets').hidden=true;$('destination').hidden=true;$('sourcePic').hidden=true;incoming=null};
$('paste').onpaste=e=>{
 let file=e.clipboardData.files[0];if(file&&file.type.startsWith('image/')){e.preventDefault();receive(file)}
};
$('dataPanel').ondrop=e=>{e.preventDefault();e.stopPropagation();if(e.dataTransfer.files.length)receive(e.dataTransfer.files[0])};
$('sheets').onchange=setupTargets;$('destination').onchange=mapCurrent;
async function readImage(file){
 let im=new Image(),src=URL.createObjectURL(file);
 try{
  await new Promise((res,rej)=>{im.onload=res;im.onerror=()=>rej(Error('無法讀取圖片'));im.src=src});
  let ratio=Math.min(1,3200/Math.max(im.width,im.height));
  let c=canvas(Math.max(1,Math.round(im.width*ratio)),Math.max(1,Math.round(im.height*ratio)));
  c.getContext('2d').drawImage(im,0,0,c.width,c.height);return c
 }finally{URL.revokeObjectURL(src)}
}
async function receive(f){
 let token=++importSerial;incoming=null;resetMap();$('destination').hidden=$('sheets').hidden=$('sourcePic').hidden=true;
 $('dataName').textContent='讀取中…';
 try{
  if(f.size>25*1024*1024)throw Error('資料檔限 25 MB。');
  let ext=f.name.split('.').pop().toLowerCase();
  let result=/^(png|jpeg|jpg|webp|bmp)$/.test(ext)?{pic:await readImage(f)}:await request('data/'+ext,f);
  if(token!==importSerial)return;
  incoming=result;$('dataName').textContent=f.name;
  if(result.pic){
   $('sourcePic').hidden=false;$('picPreview').src=result.pic.toDataURL();$('picText').disabled=!$('engine').value
  }
  $('sheets').textContent='';
  if(result.sheets){
   for(let [i,t] of result.sheets.entries())$('sheets').add(new Option(t.name+' · '+t.rows.length+' 列',i));
   $('sheets').hidden=result.sheets.length===1
  }
  setupTargets()
 }catch(e){if(token===importSerial){$('dataName').textContent=f.name;message(e.message)}}
}
$('picText').onclick=async()=>{
 if(!incoming?.pic)return;
 let token=++importSerial;resetMap();message('辨識圖片文字中…');
 try{
  const lines=await request('scan/'+$('engine').value,await png(incoming.pic));
  if(token!==importSerial)return;
  if(!lines.length)throw Error('沒有找到文字。請直接貼上。');
  incoming={sheets:[{name:'圖片辨識',rows:lines.map(r=>[r.text])}]};$('sheets').textContent='';setupTargets()
 }catch(e){message(e.message)}
};
const rowsNow=()=>incoming.sheets[+$('sheets').value||0].rows;
function setupTargets(){
 const dest=$('destination');dest.textContent='';
 dest.hidden=!!incoming.binding;
 if(!incoming.binding){
  let rows=incoming.pic?[]:rowsNow();
  let isNumeric=rows.length>1&&rows[0].length>=2&&rows.slice(1).every(row=>row.length===rows[0].length&&row.slice(1).every(t=>t!==''&&Number.isFinite(+t.replace(/%$/,''))));
  if(!incoming.pic)dest.add(new Option('對應多個文字欄位','many'));
  let firstChart,firstText;
  fieldsList.forEach(({item,o,label},i)=>{
   if(incoming.pic?o.kind!=='picture':o.kind==='picture')return;
   if(isGraph(o)&&item===cur&&firstChart==null)firstChart=i;
   if(isText(o)&&item===cur&&firstText==null)firstText=i;
   dest.add(new Option(label,i))
  });
  let active=fieldsList.findIndex(f=>f.o===selected);
  if(active>=0&&Array.from(dest.options).some(t=>t.value===String(active)))dest.value=active;
  else if(isNumeric&&firstChart!=null)dest.value=firstChart;
  else if(rows.length===1&&rows[0].length===1&&firstText!=null)dest.value=firstText
 }
 mapCurrent()
}
function prepareChart(old,cats,series){
 if(!Array.isArray(cats)||!cats.length||cats.length>1000||cats.some(v=>typeof v!=='string'||!v.trim()||v.length>150||/[\t\n\r]/.test(v)))throw Error('請檢查分類，最多 1000 筆。');
 if(!Array.isArray(series)||!series.length||series.length>8||old&&old.series.length!==series.length)throw Error('數列數量須與原圖相符。請在圖表編輯器調整數列。');
 let values=[];
 let next=series.map((s,i)=>{
  if(typeof s?.name!=='string'||!s.name.trim()||s.name.length>150||/[\t\n\r]/.test(s.name)||!Array.isArray(s.values)||s.values.length!==cats.length||s.values.some(v=>!Number.isFinite(v)||Math.abs(v)>1e15))throw Error('請核對數列名稱、數字及列數。');
  values.push(...s.values);return {name:s.name,values:s.values,color:old?.series[i].color||seriesColors[i]}
 });
 let lo=Math.min(...values),hi=Math.max(...values);
 if(old&&(old.min>lo||old.max<hi))throw Error('新數據超出原縱軸。為保留版面，請先在圖表編輯器調整上下限。');
 let min=Math.min(lo,0),max=Math.max(hi,0);if(min===max)max++;
 return {...(old||{type:'line',min,max,step:(max-min)/4,unit:''}),categories:cats,series:next,source:'manual'}
}
function pair(field,change){
 const group=dom($('mapping'),'div','','pair');dom(group,'small',field.label);
 if(change.text!==undefined){
  if(typeof change.text!=='string'||!change.text.trim()||change.text.length>20000||/[\x00-\x1f]/.test(change.text))throw Error('文字欄位需要非空的單行內容。');
  if(change.text===field.o.text){group.remove();return}
  dom(group,'strong','→ '+change.text);
  if(checkWidth({...field.o,text:change.text},field.item))dom(group,'small','文字可能超寬，套用後請核對。')
 }else if(change.chart){
  let d=change.chart,c=field.o.chart;
  if(c&&JSON.stringify(d.categories)===JSON.stringify(c.categories)&&JSON.stringify(d.series)===JSON.stringify(c.series)){group.remove();return}
  dom(group,'strong','→ '+d.categories.length+' 筆 · '+(d.type==='line'?'折線圖':'直條圖'));
  dom(group,'small',d.categories.join('、').slice(0,200));
  for(let [j,s] of d.series.entries()){
   if(c)dom(group,'small',c.series[j].name+'  '+c.series[j].values.join(' / ').slice(0,200));
   dom(group,'div','→ '+s.name+'  '+s.values.join(' / ').slice(0,250))
  }
  dom(group,'small','其他文字框中的合計、平均不會自動重算。')
 }else dom(group,'strong','→ 新圖片將置中裁切，維持原來的外框。');
 proposals.push({...field,change})
}
function multiText(rows){
 if(rows.length>300)throw Error('請選取 300 行內的文字，或改用圖表。');
 let pairs=rows.map(r=>[r.length>1?r[0]:'',r.length>1?r.slice(1).join(' '):r[0]]);
 if(pairs.length===2&&rows[0].length>2&&rows[0].length===rows[1].length)pairs=rows[0].map((name,i)=>[name,rows[1][i]]);
 if(rows[0].length===2&&/^(欄位|field|key|id)$/i.test(rows[0][0]))pairs.shift();
 let selects=[];
 function refresh(){
  proposals=[];let touched=new Set();
  for(let [sel,text] of selects){
   if(!sel.value)continue;
   if(touched.has(sel.value)){proposals=[];message('同一欄位選了兩次，請重新選擇。');return}
   touched.add(sel.value);let f=fieldsList[+sel.value];
   if(f.o.text!==text)proposals.push({...f,change:{text}})
  }
  message(proposals.length?'':'請從下拉選單指定對應的文字框。')
 }
 for(let [name,value] of pairs){
  if(!value||value.length>20000)continue;
  let item=dom($('mapping'),'div','','pair');dom(item,'strong',(name?name+' → ':'')+value);
  let sel=dom(item,'select','');sel.add(new Option('略過此列',''));
  let matches=[];
  fieldsList.forEach(({o,label},i)=>{
   if(!isText(o))return;
   sel.add(new Option(label,i));
   if(name&&(o.id===name||o.text===name||o.label===name))matches.push(i)
  });
  if(matches.length===1)sel.value=matches[0];selects.push([sel,value]);sel.onchange=refresh
 }
 refresh()
}
function mapCurrent(){
 resetMap();
 try{
  if(incoming.binding){
   let map=new Map(fieldsList.filter(f=>f.o.id).map(f=>[f.o.id,f]));
   for(let [id,v] of Object.entries(incoming.binding.values)){
    let f=map.get(id);if(!f)throw Error('找不到欄位。請開啟匯出這份模板的 Agent ZIP。');
    if(isText(f.o))pair(f,{text:v});
    else if(isGraph(f.o)&&f.o.chart)pair(f,{chart:prepareChart(f.o.chart,v.categories,v.series)});
    else throw Error('模板只接受文字與有數據的圖表。')
   }
  }else if(incoming.pic){
   if(!$('destination').value)throw Error('要換照片，請先用「拆出圖片」框住原圖。也可按下方按鈕辨識文字。');
   let f=fieldsList[+$('destination').value],p=incoming.pic,aspect=f.o.w/f.o.h;
   let w=Math.min(p.width,p.height*aspect),h=w/aspect;
   pair(f,{replacement:true,imageData:cut(p,{x:(p.width-w)/2,y:(p.height-h)/2,w,h}).toDataURL()})
  }else{
   let rows=rowsNow(),target=$('destination').value;
   if(target==='many'){multiText(rows);return}
   let f=fieldsList[+target];if(!f)throw Error('請先建立可編輯的文字或圖表。');
   if(isText(f.o))pair(f,{text:rows.map(r=>r.join(' ')).join(' ')});
   else{
    let [head,...data]=rows;
    if(head.length<2||data.some(r=>r.length!==head.length))throw Error('第一列需含欄名，第一欄為分類，其他各欄數值不可缺漏。');
    let series=head.slice(1).map((name,j)=>({name,values:data.map(r=>{
     let v=r[j+1].trim();if(!v)throw Error('請先補齊空白數字。');
     return Number(v.replace(/%$/,''))
    })}));
    let chart=prepareChart(f.o.chart,data.map(r=>String(r[0])),series);
    if(data.some(row=>row.slice(1).some(v=>v.endsWith('%')))){
     if(chart.unit&&chart.unit!=='%')throw Error('原圖單位不符，請先調整圖表單位。');
     chart.unit='%'
    }
    pair(f,{chart})
   }
  }
  message(proposals.length?'':'內容相同，沒有需要替換的資料。')
 }catch(e){proposals=[];message(e.message)}
}
$('commitData').onclick=()=>{
 if(!proposals.length)return;
 let items=new Set(proposals.map(p=>p.item));
 for(let item of items)snapshot(item);
 let n=proposals.length;
 for(let {o,change} of proposals){Object.assign(o,change);if(isText(o))o.confidence=null}
 closeModal('dataPanel');select(null);
 tip('已替換 '+n+' 個欄位。保留原本字型與位置，可用「左右對照」核對。復原以目前圖片為單位。')
};
$('tryData').onclick=()=>{
 dataStart();resetMap();$('destination').hidden=true;$('dataName').textContent='示範資料 · 下週閱讀紀錄';
 let source={'本週閱讀時間統計':'第二週閱讀時間統計','175 分鐘':'200 分鐘','平均每天閱讀 35 分鐘':'平均每天閱讀 40 分鐘'};
 for(let f of fieldsList){
  if(isText(f.o)&&Object.prototype.hasOwnProperty.call(source,f.o.text))pair(f,{text:source[f.o.text]});
  if(isGraph(f.o)&&f.o.chart&&f.o.chart.categories.length===5&&f.o.chart.series.length===1){
   let s=f.o.chart.series[0];pair(f,{chart:prepareChart(f.o.chart,f.o.chart.categories,[{name:s.name,values:[35,40,25,55,45]}])})
  }
 }
 message(proposals.length?'':'已套用示範資料。')
};
function fitPage(){
 let el=$('stage'),area=$('work');
 if(!cur||!cv.height||!area.offsetWidth)return;
 let value=innerWidth>860&&$('zoom').value==='1'&&$('originalPane').hidden?
  Math.max(180,Math.floor((area.clientHeight-43)*cv.width/cv.height))+'px':'none';
 if(el.style.maxWidth!==value)el.style.maxWidth=value
}
if(typeof ResizeObserver!=='undefined')new ResizeObserver(fitPage).observe($('work'));
window.addEventListener('resize',fitPage);

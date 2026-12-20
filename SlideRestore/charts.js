'use strict';
// A chart stays a picture until its values are supplied. Its crop is always kept for review.
const isGraph=o=>o.kind==='chart';
function inside(candidate,b){
 const a=candidate.mask||candidate,x=a.x+a.w/2,y=a.y+a.h/2;
 return x>=b.x&&x<b.x+b.w&&y>=b.y&&y<b.y+b.h
}
function graphTitle(o){
 if(!o.chart)return '圖表圖片 · 待補數據';
 return (o.chart.type==='line'?'折線圖':'直條圖')+' · '+o.chart.series[0].name
}
function chartCanvas(c,o){
 const d=o.chart,n=d.categories.length,k=d.series.length;
 c.save();c.translate(o.x,o.y);c.beginPath();c.rect(0,0,o.w,o.h);c.clip();
 c.fillStyle=o.bg;c.fillRect(0,0,o.w,o.h);
 let fs=Math.max(3,Math.min(o.w/27,o.h/13));
 c.font='500 '+fs+'px "'+defaultFont+'",sans-serif';c.textBaseline='middle';
 let l=Math.min(.32*o.w,Math.max(c.measureText(String(d.max)).width,c.measureText(String(d.min)).width)+fs);
 let t=fs*1.15,b=o.h-fs*(k>1?3.4:2),w=o.w-l-fs*.7;
 let yy=v=>b-(v-d.min)*(b-t)/(d.max-d.min),dx=w/n,xx=i=>l+(i+.5)*dx;
 c.lineWidth=Math.max(fs*.06,.5);c.textAlign='right';
 for(let i=0;i<=Math.min(100,Math.floor((d.max-d.min)/d.step+1e-7));i++){
  let v=+(d.min+i*d.step).toPrecision(10),y=yy(v);
  c.strokeStyle='#c4cdd5';c.beginPath();c.moveTo(l,y);c.lineTo(l+w,y);c.stroke();
  c.fillStyle='#23354b';c.fillText(v,l-fs*.4,y,Math.max(1,l-fs*.5))
 }
 c.textAlign='center';c.fillStyle='#23354b';
 let skip=Math.max(1,Math.ceil(fs*2.5/dx));
 d.categories.forEach((v,i)=>{if(!(i%skip))c.fillText(v,xx(i),b+fs,dx*skip*.94)});
 d.series.forEach((s,j)=>{
  let x=i=>xx(i)+(d.type==='line'?0:(j-(k-1)/2)*dx/(k+1.5));
  let bar=dx/(k+1.5),zero=yy(clamp(0,d.min,d.max));
  c.fillStyle=s.color;c.strokeStyle=s.color;c.lineWidth=fs*.17;
  if(d.type==='line'){
   c.beginPath();s.values.forEach((v,i)=>i?c.lineTo(x(i),yy(v)):c.moveTo(x(i),yy(v)));c.stroke()
  }
  s.values.forEach((v,i)=>{
   if(d.type==='column')c.fillRect(x(i)-bar*.5,yy(v),bar,zero-yy(v));
   else if(n<65){c.beginPath();c.arc(x(i),yy(v),fs*.26,0,2*Math.PI);c.fill()}
   if(n*k<=12){
    c.fillStyle='#23354b';c.fillText(v+(d.unit||''),x(i),yy(v)-fs*.75,dx*.95/k);c.fillStyle=s.color
   }
  });
  if(k>1)c.fillText(s.name,(j+.5)*o.w/k,o.h-fs*.68,o.w*.88/k)
 });
 c.restore()
}
const seriesColors=['#087c83','#cc6537','#5848ca','#4178c2','#248252','#b54870','#645435','#56829c'];
let editing,replaceList,parsed;
function encodeGrid(d){
 const data=[['分類',...d.series.map(s=>s.name)],...d.categories.map((v,j)=>[v,...d.series.map(s=>s.values[j])])];
 return data.map(r=>r.join('\t')).join('\n')
}
function parseGrid(){
 const txt=$('values').value.trim();
 if(!txt)throw Error('請貼上分類與數值，或保留圖片。');
 const lines=txt.split(/\r?\n/);
 if(lines.length<2||lines.length>1001)throw Error('請提供一列欄名與 1 到 1000 列數據。');
 const sep=lines.some(a=>a.includes('\t'))?'\t':',';
 const table=lines.map(a=>a.split(sep).map(v=>v.trim())),head=table.shift();
 if(head.length<2||head.length>9||head.slice(1).some(v=>!v||v.length>150))throw Error('第一列請填分類欄名及 1 至 8 組數列名稱。');
 const cats=[],series=head.slice(1).map((v,j)=>({name:v,color:j===0?$('lineColor').value:editing.chart?.series[j]?.color||seriesColors[j],values:[]}));
 let lo=Infinity,hi=-Infinity;
 for(let [j,row] of table.entries()){
  if(!row[0]||row[0].length>150||row.length!==head.length)throw Error('第 '+(j+2)+' 列的分類或欄數有誤。');
  cats.push(row[0]);
  for(let i=1;i<row.length;i++){
   let v=Number(row[i]);
   if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(row[i])||!Number.isFinite(v)||Math.abs(v)>1e15)throw Error('第 '+(j+2)+' 列請填數字。不要包含單位、千分位或空格。');
   lo=Math.min(lo,v);hi=Math.max(hi,v);series[i-1].values.push(v)
  }
 }
 const get=(id,fallback)=>$(id).value===''?fallback:+$(id).value;
 const min=get('lo',Math.min(0,lo)),max=get('hi',Math.max(0,hi,min===hi?min+1:hi));
 if(!(max>min)||lo<min||hi>max||Math.max(Math.abs(min),Math.abs(max))>1e15)throw Error('請確認縱軸範圍包含所有數值，最大值須大於最小值。');
 const step=get('interval',(max-min)/4),unit=$('unit').value.trim();
 if(!(step>0)||step>max-min||(max-min)/step>100)throw Error('刻度間距必須大於零，請設定 1 至 100 格。');
 if(/["\\]/.test(unit))throw Error('單位不可包含雙引號或反斜線。');
 const unedited=editing.chart&&encodeGrid(editing.chart)===txt&&unit===(editing.chart.unit||'');
 return {type:$('kind').value,categories:cats,series,unit,min,max,step,source:$('estimate').checked?'estimated':unedited&&editing.chart.source!=='estimated'?editing.chart.source:'manual'}
}
function previewGraph(){
 parsed=null;$('err').textContent='';
 try{parsed=parseGrid()}catch(e){if($('values').value.trim())$('err').textContent=e.message}
 $('after').hidden=!parsed;$('noData').hidden=!!parsed;$('applyChart').disabled=!parsed;
 if(parsed){
  const a=$('after');a.width=720;a.height=330;
  chartCanvas(a.getContext('2d'),{...editing,chart:parsed,x:0,y:0,w:a.width,h:a.height})
 }
}
function editGraph(o){
 resetTrace();editing=o;let d=o.chart,b=o.crop,img=cut(raw,b);
 let before=$('before');before.width=img.width;before.height=img.height;
 before.getContext('2d').drawImage(img,0,0);
 $('kind').value=d?.type||'line';$('unit').value=d?.unit||'';$('lineColor').value=d?.series[0].color||seriesColors[0];
 $('lo').value=d?.min??'';$('hi').value=d?.max??'';$('interval').value=d?.step??'';
 $('estimate').checked=d?.source==='estimated';$('values').value=d?encodeGrid(d):'';
 replaceList=cur.objects.includes(o)?[]:cur.objects.filter(x=>inside(x,b));
 $('replace').textContent=replaceList.length?'框內的 '+replaceList.length+' 個物件會合併到這張圖表。可按「復原」取消。':'';
 $('later').hidden=cur.objects.includes(o)&&!d;
 previewGraph();showModal('graph');if(!d)startTrace();else $('values').focus()
}
function finishGraph(data){
 let exists=cur.objects.includes(editing);
 if(!data&&editing.chart&&!confirm('這會把目前數據換回原圖。要繼續嗎？'))return;
 snapshot();editing.chart=data;
 if(!exists){cur.objects=cur.objects.filter(o=>!replaceList.includes(o));cur.objects.push(editing)}
 closeModal('graph');select(editing);
 tip(data?'圖表已建立。匯出後可在 PowerPoint 的「圖表設計」中編輯資料。':'已保留原圖。Agent 資料包會標記這個範圍尚未填入數據。')
}
for(let id of ['values','kind','lineColor','lo','hi','interval','unit','estimate'])$(id).oninput=previewGraph;
$('applyChart').onclick=()=>{if(parsed)finishGraph(parsed)};
$('later').onclick=()=>finishGraph(null);
$('changeChart').onclick=()=>editGraph(selected);
$('chartHint').onclick=()=>$('chartTool').click();
cv.ondblclick=()=>{if(selected&&isGraph(selected)&&view==='edit')editGraph(selected)};
function demoChart(){
 let b={x:615,y:207,w:510,h:197},o=make(raw,'chart',b,cur);
 o.chart={type:'line',categories:['週一','週二','週三','週四','週五'],series:[{name:'閱讀時間',values:[20,35,30,50,40],color:'#087c83'}],min:0,max:60,step:20,unit:'分',source:'reviewed-example'};
 o.bg='#ffffff';
 cur.objects=cur.objects.filter(a=>!inside(a,b));cur.objects.push(o)
}

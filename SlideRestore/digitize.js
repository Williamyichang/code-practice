'use strict';
// Estimate only single-valued, evenly spaced, linear-axis color plots.
// A failed calibration never produces sample data.
let traceSerial=0;
const traceTip='估讀需要淺色背景、水平格線及單條彩色折線。刻度讀不到時請輸入上下限。';
function resetTrace(){
 traceSerial++;$('digitize').open=false;
 for(let id of ['axisHigh','axisLow','pointCount'])$(id).value='';
 $('traceStatus').textContent=traceTip;$('trace').disabled=false
}
function locateCurve(img){
 const w=img.width,h=img.height;
 if(w<72||h<48)throw Error('範圍太小。請框選包含座標軸、刻度和整條曲線的圖表。');
 const d=img.getContext('2d').getImageData(0,0,w,h).data;
 let lines=[],last=-3,columns=Array.from({length:w},()=>[]);
 for(let y=0;y<h;y++){
  let n=0,l=w,r=0,run=0;
  for(let x=0;x<w;x++){
   let p=4*(y*w+x),a=d[p],b=d[p+1],c=d[p+2],mx=Math.max(a,b,c),mn=Math.min(a,b,c);
   if(d[p+3]<105)continue;
   if(mx-mn>45&&mx>78&&mn<190)columns[x].push(y);
   if(mx-mn<37&&mx<248){n++;run++;if(run>=Math.max(5,w*.06)){l=Math.min(l,x-run+1);r=x}}else run=0
  }
  if(n>w*.47&&r-l>w*.55){
   if(y-last>1)lines.push({y,l,r,n});else if(n>lines[lines.length-1].n)lines[lines.length-1]={y,l,r,n};
   last=y
  }
 }
 if(lines.length<2||lines.length>60)throw Error('找不到明確的水平格線。請改貼原始數據，或保留圖片。');
 let top=lines[0],bottom=lines[lines.length-1],dy=(bottom.y-top.y)/(lines.length-1);
 if(bottom.y-top.y<h*.35||lines.some((a,i)=>Math.abs(a.y-top.y-i*dy)>Math.max(3,.13*dy)))throw Error('格線不是等距刻度，無法可靠換算。請提供原始數據。');
 const l=Math.round(lines.map(q=>q.l).sort((a,b)=>a-b)[Math.floor(lines.length/2)]);
 const r=Math.round(lines.map(q=>q.r).sort((a,b)=>a-b)[Math.floor(lines.length/2)]);
 let curve=[],maxGap=0,ambiguous=0;
 for(let x=l;x<=r;x++){
  const a=columns[x].filter(y=>y>=top.y-4&&y<=bottom.y+4);
  if(!a.length)continue;
  if(a[a.length-1]-a[0]>Math.max(15,h*.12))ambiguous++;
  if(curve.length)maxGap=Math.max(maxGap,x-curve[curve.length-1].x);
  curve.push({x,y:(a[0]+a[a.length-1])/2,n:a.length})
 }
 if(curve.length<(r-l)*.48||maxGap>Math.max(5,w*.035)||ambiguous>curve.length*.05)throw Error('無法分離單條連續折線，請提供原始數據。');
 let thickness=curve.map(q=>q.n).sort((a,b)=>a-b)[Math.floor(curve.length/2)];
 let peaks=[];
 for(let p of curve.filter(q=>q.n>=Math.max(5,thickness*1.85))){
  let prev=peaks[peaks.length-1];
  if(!prev||p.x-prev.end>3)peaks.push({start:p.x,end:p.x});
  else prev.end=p.x
 }
 let xs=peaks.map(p=>(p.start+p.end)/2),step=(xs[xs.length-1]-xs[0])/(xs.length-1);
 if(xs.length<2||xs.length>100||xs[0]-curve[0].x>w*.045||curve[curve.length-1].x-xs[xs.length-1]>w*.045||xs.some((x,i)=>Math.abs(x-xs[0]-step*i)>step*.13))xs=[];
 return {curve,top,bottom,l,r,dy,xs,lines}
}
async function axisNumber(img,x,y,h){
 if(!$('engine').value||x<10)return null;
 let margin=Math.round(clamp(h*.32,10,img.height*.115)),scale=clamp(60/margin,1,5);
 let c=canvas(Math.round(x*scale+34),Math.round(2*margin*scale+34)),g=c.getContext('2d');
 g.fillStyle='white';g.fillRect(0,0,c.width,c.height);g.drawImage(img,0,y-margin,x-1,2*margin,17,17,x*scale,2*margin*scale);
 const {value}=await request('axis/'+$('engine').value,await png(c));
 return /^-?\d+(\.\d+)?$/.test(value.trim())?Number(value):null
}
async function startTrace(){
 let token=++traceSerial,init=$('values').value;
 const img=$('before'),status=$('traceStatus');$('digitize').open=true;$('trace').disabled=true;
 const cancelled=()=>token!==traceSerial||activeModal!=='graph'||init!==$('values').value;
 try{
  status.textContent='檢查刻度和折線中…';
  let {curve,top,bottom,l,dy,xs,lines}=locateCurve(img);
  let high=$('axisHigh').value,low=$('axisLow').value;
  if(high===''||low===''){
   let highOCR=await axisNumber(img,l,top.y,dy);
   if(cancelled())return;
   let lowOCR=await axisNumber(img,l,bottom.y,dy);
   if(cancelled())return;
   if(highOCR!=null&&lowOCR!=null&&highOCR<=lowOCR)throw Error('刻度讀值無法驗證，請手動輸入上下限。');
   if(high===''&&highOCR!=null)high=$('axisHigh').value=String(highOCR);
   if(low===''&&lowOCR!=null)low=$('axisLow').value=String(lowOCR)
  }
  if(!$('pointCount').value&&xs.length)$('pointCount').value=xs.length;
  let count=+$('pointCount').value;
  if(high===''||low===''||!(+high>+low))throw Error('請輸入最上、最下兩條格線對應數值，再按「估讀折線」。');
  if(!Number.isInteger(count)||count<2||count>100)throw Error('請填入 2 至 100 個等距資料點，再按「估讀折線」。');
  let first=xs.length?xs[0]:curve[0].x,end=xs.length?xs[xs.length-1]:curve[curve.length-1].x;
  let result=['分類\t估讀值'];
  for(let i=0;i<count;i++){
   let x=xs.length===count?xs[i]:first+i*(end-first)/(count-1);
   let sample=curve.reduce((a,b)=>Math.abs(a.x-x)<Math.abs(b.x-x)?a:b);
   if(Math.abs(sample.x-x)>Math.max(3,img.width*.015))throw Error('折線有缺口，請改用原始數據。');
   let v=(+low)+(bottom.y-clamp(sample.y,top.y,bottom.y))*(high-low)/(bottom.y-top.y);
   result.push(String(i+1)+'\t'+String(+v.toFixed(2)))
  }
  if(cancelled())return;
  $('kind').value='line';$('lo').value=low;$('hi').value=high;
  $('interval').value=(high-low)/(lines.length-1);$('values').value=result.join('\n');
  $('estimate').checked=true;previewGraph();status.textContent='已估讀 '+count+' 點。橫軸使用序號，請依原圖修改分類、單位與數值，再按「套用圖表」。'
 }catch(e){if(!cancelled())status.textContent=e.message}
 finally{if(token===traceSerial)$('trace').disabled=false}
}
$('trace').onclick=()=>{if(!$('values').value.trim()||confirm('以圖片估讀結果取代目前的數據？'))startTrace()};

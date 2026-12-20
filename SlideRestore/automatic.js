'use strict';
// One file per job. Never regenerate a bundle from a stale selection.
let resultUrl='';
function releaseResult(){
 if(resultUrl){
  const old=resultUrl;resultUrl='';
  setTimeout(()=>URL.revokeObjectURL(old),30000);
 }
}
function describeRoute(){
 $('routeInfo').textContent=$('full').checked?'自動下載 ZIP，內含簡報、JSON、MD 和核對清單。':'先確認文字、字級和圖表，再匯出簡報與模板。';
 $('chooseLabel').textContent=$('full').checked?'選檔並自動轉換':'選擇 PPTX';
}
for(const id of ['semi','full'])$(id).onchange=describeRoute;
describeRoute();
function startOver(){
 if(dirty&&!confirm('尚有未儲存的校對。確定捨棄並回到首頁？'))return;
 if(!$('busy').hidden)return;
 if(activeModal)closeModal(activeModal);
 for(const url of urls)URL.revokeObjectURL(url);
 urls=[];doc=cur=selected=raw=drag=null;dirty=false;demo=false;
 imagesByData.clear();incoming=null;proposals=[];fieldsList=[];
 $('pages').textContent='';$('layers').textContent='';
 mainView.hidden=true;document.body.classList.add('homepage');$('welcome').hidden=false;
 for(const id of ['open','fileName','next','homeMode'])$(id).hidden=true;
 setStep(1);describeRoute();welcomeStatus();window.scrollTo(0,0);
}
$('homeMode').onclick=startOver;
$('restartAuto').onclick=startOver;
$('onlyPpt').onclick=()=>{closeModal('finished');saveFile(false)};
$('again').onclick=()=>{
 if(!resultUrl)return;
 const a=document.createElement('a');a.href=resultUrl;
 a.download=filename.replace(/\.pptx$/i,'')+'_auto.zip';
 document.body.append(a);a.click();a.remove();
};
function issuesForReview(){
 const issues=[];
 for(const s of doc.slides){
  if(s.skipped)issues.push({page:s.page,reason:s.skipped+' 張特殊圖片保留原樣'});
  if(!s.ids.length&&!s.skipped)issues.push({page:s.page,reason:'沒有可拆解的圖片，沿用原頁'});
 }
 if(demo)issues.push({page:1,reason:'內建範例已套用人工校對資料'});
 else if(doc.items.length&&(!$('engine').value||$('engine').value==='eng'))
  issues.push({page:doc.items[0].page,reason:$('engine').value?'目前只辨識英文，繁中需安裝 chi_tra':'未安裝 OCR，請改用框選文字或安裝語言包'});
 for(const i of doc.items){
  const add=(reason,o)=>issues.push({page:i.page,image:i.id,reason,id:o?.id,preview:o?.text?.slice(0,60)});
  if(i.imageError)add('圖片無法完整處理，請檢查原圖');
  if(i.ocrError)add('文字辨識失敗，請重新辨識或框選');
  if(i.chartWarning)add('圖表判讀未完成，請手動框選');
  if(!i.objects.some(isText)&&!i.ocrError)add('沒有辨識到文字，請檢查是否漏字');
  for(const o of i.objects){
   if(isGraph(o)&&!o.chart)add('無法校準，圖表保留為圖片，可填入實際數據',o);
   if(o.chart?.source==='estimated')add('折線數值為推估，請核對分類、刻度與單位',o);
   if(isText(o)&&flagged(o,i)){
    const reasons=[];
    if(o.confidence!=null&&o.confidence<80)reasons.push('辨識信心偏低');
    if(checkWidth(o,i))reasons.push('文字可能超寬');
    add(reasons.join('、'),o)
   }
  }
 }
 return issues
}
async function inspectIssue(issue){
 closeModal('finished');
 await busy('前往第 '+issue.page+' 頁',async()=>{
  const slide=doc.slides[issue.page-1],item=doc.items[issue.image??slide.ids[0]];
  await show(item?.imageError?null:item,slide);setMode(false);
  if(cur&&issue.id)select(item.objects.find(o=>o.id===issue.id)||null);
  tip(issue.reason+'。修改後請重新匯出。')
 })
}
function fillChecklist(issues){
 $('checkTitle').textContent=issues.length?'建議核對 '+issues.length+' 項 · 點選前往':'沒有自動標記的項目，仍建議核對原稿。';
 const list=$('checkList');list.textContent='';
 for(const issue of issues){
  const b=document.createElement('button'),page=document.createElement('b');
  page.textContent='第 '+issue.page+' 頁';
  b.append(page,issue.reason+(issue.preview?'　'+issue.preview:''));
  b.onclick=()=>inspectIssue(issue);list.append(b)
 }
}
async function finishAutomatic(){
 $('cancel').hidden=true;
 const objects=doc.items.flatMap(i=>i.objects);
 const ready=objects.some(o=>isText(o)||o.chart)||doc.slides.some(s=>s.native||s.charts);
 if(ready)await stageObjects(true);
 const issues=issuesForReview();
 fillChecklist(issues);
 for(const id of ['again','onlyPpt','zipTip'])$(id).hidden=!ready;
 $('inspectAuto').textContent=ready?'返回校對':'開始手動校對';
 if(!ready){
  $('finishTitle').textContent='需要手動校對';
  $('finishSummary').textContent='未找到可編輯的文字或圖表，已保留原稿，未自動下載。可框選文字或確認 OCR 語言包後重試。';
 }else{
  $('progress').textContent='建立可編輯簡報、模板與核對清單';
  const blob=await request('automatic',JSON.stringify({name:filename,issues}),true);
  releaseResult();resultUrl=URL.createObjectURL(blob);
  totals();$('finishTitle').textContent='已產生完整 ZIP';
  $('finishSummary').textContent=$('summary').textContent+(demo?' 範例使用人工校對資料。':'')+' 若下載未開始，請按下方按鈕。';
  tip('已產生 ZIP。需要換資料可按「換入新資料」，修改後請重新匯出。');
 }
 setStep(3);showModal('finished');
 if(ready){$('again').click();dirty=false}
}

// Group long, nearly horizontal, neutral gridlines. Do not use fixed slide coordinates.
function plotCandidates(src){
 const w=src.width,h=src.height;
 if(w<120||h<80)return [];
 const bytes=src.getContext('2d').getImageData(0,0,w,h).data;
 const groups=[],minLen=Math.max(84,Math.round(w*.14)),slack=Math.max(3,Math.round(w*.006));
 for(let y=0;y<h;y++){
  let start=-1,end=-1,run=0;
  for(let x=0;x<=w;x++){
   const i=(y*w+x)*4,r=bytes[i],g=bytes[i+1],b=bytes[i+2],mx=Math.max(r,g,b);
   if(x<w&&bytes[i+3]>180&&mx<248&&mx>=80&&mx-Math.min(r,g,b)<37){
    if(++run>=Math.max(10,w*.018)){
     if(start<0)start=x-run+1;
     end=x;
    }
   }else run=0;
   if(start>=0&&(x-end>w*.05||x===w)){
    if(end-start>=minLen){
     let group=groups.find(a=>Math.abs(a.x-start)<=slack*2&&Math.abs(a.end-end)<=slack*2);
     if(!group&&groups.length<120){group={x:start,end,rows:[]};groups.push(group)}
     if(group){
      const row=group.rows[group.rows.length-1];
      if(row&&row.last===y-1)row.last=y;else group.rows.push({y,last:y})
     }
    }
    start=-1
   }
  }
 }
 const boxes=[];
 for(const g of groups){
  const rows=g.rows.filter(a=>a.last-a.y<Math.max(4,h*.008)).map(a=>a.y);
  for(let i=0;i+2<rows.length;){
   const dy=rows[i+1]-rows[i];
   if(dy<10){i++;continue}
   let j=i+1;
   while(j+1<rows.length&&Math.abs(rows[j+1]-rows[j]-dy)<=Math.max(2,dy*.09))j++;
   if(j-i<2||rows[j]-rows[i]<Math.max(45,h*.08)){i++;continue}
   const left=Math.max(0,Math.round(g.x-Math.min(dy, .13*(g.end-g.x))));
   const top=Math.max(0,Math.round(rows[i]-.38*dy));
   const right=Math.min(w,Math.round(g.end+.4*dy));
   const bottom=Math.min(h,Math.round(rows[j]+.84*dy));
   boxes.push({x:left,y:top,w:right-left,h:bottom-top});
   if(boxes.length===12)return boxes;
   i=j+1
  }
 }
 return boxes
}
async function estimatePlot(img,plot,item,box){
 const {xs,top,bottom,lines,l,dy,curve}=plot;
 if(xs.length<3||!$('engine').value)return null;
 const mid=lines[Math.floor(lines.length/2)];
 const high=await axisNumber(img,l,top.y,dy);
 if(stop||high==null)return null;
 const low=await axisNumber(img,l,bottom.y,dy);
 if(stop||low==null||high<=low||Math.max(Math.abs(low),Math.abs(high))>1e14)return null;
 const center=await axisNumber(img,l,mid.y,dy);
 const step=(high-low)/(lines.length-1);
 if(center==null||Math.abs(center-(high-lines.indexOf(mid)*step))>step*.06)return null;
 const samples=xs.map(x=>curve.reduce((a,b)=>Math.abs(a.x-x)<Math.abs(b.x-x)?a:b));
 const values=samples.map(q=>clamp(+((low+(bottom.y-q.y)*(high-low)/(bottom.y-top.y)).toFixed(2)),low,high));
 const p=samples[Math.floor(samples.length/2)];
 const rgb=img.getContext('2d').getImageData(p.x,Math.round(p.y),1,1).data;
 const color='#'+Array.from(rgb.slice(0,3),v=>v.toString(16).padStart(2,'0')).join('');
 const cats=xs.map(x=>item.objects.find(o=>isText(o)&&o.confidence>=80&&o.text.length<=80&&o.y>box.y+bottom.y&&
  inside(o,box)&&Math.abs(o.x+o.w/2-box.x-x)<(xs[1]-xs[0])*.4)?.text);
 return {type:'line',categories:cats.every(Boolean)?cats:xs.map((_,i)=>String(i+1)),
  series:[{name:'推估值',values,color}],unit:'',min:low,max:high,step,source:'estimated'}
}
async function autoCharts(src,item){
 for(const b of plotCandidates(src)){
  if(stop)return;
  if(item.objects.some(o=>isGraph(o)&&inside(o,b)))continue;
  const img=cut(src,b);
  let plot;
  try{plot=locateCurve(img)}catch(e){continue}
  if(plot.lines.length<3||plot.xs.length<3)continue;
  const obj=make(src,'chart',b,item);
  let chart=null;
  try{chart=await estimatePlot(img,plot,item,b)}catch(e){item.chartWarning=true}
  if(stop)return;
  obj.chart=chart;
  if(!item.objects.length)snapshot(item);
  item.objects=item.objects.filter(o=>!inside(o,b));
  item.objects.push(obj)
 }
}

'use strict';
// The image is expressed in pixels. The slide is expressed in EMU.
// Map glyphs to a fixed scale shared by all images in the same presentation.
const roles={title:'主標',metric:'重點數值',section:'小標',body:'內文',label:'流程標籤',note:'註解',custom:'自訂'};
const basePoints={title:28,metric:35,section:17,body:17,label:14,note:10};
function cjkSpacing(str){
 return str.trim().replace(/([\u3400-\u9fff])[\t \u3000]+(?=[\u3400-\u9fff])/g,'$1')
  .replace(/([\u3400-\u9fff])\s+([，。！？：；、）】])/g,'$1$2')
  .replace(/([（【])\s+([\u3400-\u9fff])/g,'$1$2')
  .replace(/([（(])[\t ]+/g,'$1').replace(/[\t ]+([）)])/g,'$1')
  .replace(/([\u3400-\u9fff])\s*([／/])\s*(?=[\u3400-\u9fff])/g,'$1$2')
}
function inkMetrics(src,o){
 const b=o.mask||o;
 const x=Math.max(0,b.x),y=Math.max(0,b.y),w=Math.min(b.w,src.width-x),h=Math.min(b.h,src.height-y);
 if(w<1||h<1)return {height:b.h,mid:b.y+b.h/2,density:0};
 let a=src.getContext('2d').getImageData(x,y,w,h).data;
 const bg=parseInt(o.bg.slice(1),16),rgb=[bg>>16,(bg>>8)&255,bg&255];
 let top=h,bot=-1,ink=0;
 for(let j=0;j<h;j++){
  let n=0;
  for(let i=0,p=j*w*4;i<w;i++,p+=4){
   if(a[p+3]>=128&&Math.abs(a[p]-rgb[0])+Math.abs(a[p+1]-rgb[1])+Math.abs(a[p+2]-rgb[2])>120)n++;
  }
  // Ignore isolated antialiasing pixels and adjacent horizontal rules.
  if(n>=Math.max(1,w*.012)&&n<w*.95){top=Math.min(top,j);bot=j;ink+=n}
 }
 if(top>bot)return {height:h,mid:y+h/2,density:0};
 return {height:bot-top+1,mid:y+(top+bot+1)/2,density:ink/(w*(bot-top+1))}
}
function guessRole(o,item,src){
 const m=inkMetrics(src,o),han=/[\u3400-\u9fff]/.test(o.text),size=m.height/item.px/(han ? .93 : .76);
 if(/^\d{1,2}\s*[\u3400-\u9fff]/.test(o.text)&&size>=13&&size<23)return 'section';
 if(/^\d+([.,]\d+)?\s*(?:[a-zA-Z%°℃Ωμ]+|[\u3400-\u9fff]{1,4})$/.test(o.text)&&size>=24)return 'metric';
 if(size>=23&&m.mid<src.height*.32)return 'title';
 if(size>=21)return 'section';
 if(size<12.7)return 'note';
 if(size<15.8)return 'label';
 return 'body'
}
function styleRow(o,role){
 o.role=role;
 if(role==='custom')return;
 o.font=globalFamily();
 const val=+$('size_'+role).value;
 o.pt=val>=1&&val<=500?val:basePoints[role];
 o.bold=['title','metric','section','label'].includes(role);o.spacing=0
}
function widthPx(o,item){
 ctx.save();typeface(ctx,{...o,spacing:0},item.px);
 const width=ctx.measureText(o.text).width+Math.max(0,[...o.text].length-1)*o.spacing*item.px;
 ctx.restore();return width
}
function checkWidth(o,item){
 if(!isText(o))return false;
 return widthPx(o,item)>Math.min(o.w*1.065+2,item.W-o.x+1)
}
function globalFamily(){return $('family').value.trim()||defaultFont}
function initFonts(){
 $('family').value=defaultFont;
 for(const [k,v] of Object.entries(roles)){
  $('role').add(new Option(v,k));
  if(k==='custom')continue;
  let l=document.createElement('label'),e=document.createElement('input');
  l.textContent=v;e.type='number';e.min=1;e.step=.5;e.max=500;e.id='size_'+k;e.value=basePoints[k];l.append(e);$('scales').append(l)
 }
 $('role').onchange=()=>{if(!selected)return;snapshot();styleRow(selected,$('role').value);sync()};
 $('uniform').onclick=()=>{
  if(!cur)return;
  const targets=$('scope').value==='all'?doc.items:[cur];
  let n=0,wide=0;
  for(let i of targets){
   if(!i.objects.some(isText))continue;
   snapshot(i);
   for(let o of i.objects.filter(isText)){
    if(o.role&&o.role!=='custom')styleRow(o,o.role);
    o.font=globalFamily();n++;if(checkWidth(o,i))wide++
   }
  }
  view='edit';sync();tip('已統一 '+n+' 個文字物件的字型。自訂字級保留。'+(wide?wide+' 行可能超寬，請校對標有「超寬」的文字。':''))
 };
 $('fontOnly').onclick=()=>{
  let n=0;
  for(let i of ($('scope').value==='all'?doc.items:[cur])){
   if(!i?.objects.some(isText))continue;
   snapshot(i);for(let o of i.objects.filter(isText)){o.font=globalFamily();n++}
  }
  view='edit';sync();tip('已套用字型至 '+n+' 行，保留原字級與粗體。')
 }
}

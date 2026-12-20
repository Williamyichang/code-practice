// Run with Node.js 18+. Uses only built-in modules and isolated in-memory inputs.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const test=require('node:test'),assert=require('node:assert/strict');
const controls={};
const context=vm.createContext({
 $:id=>controls[id]??=(id==='semi'?{checked:true}:{}),
 stop:false,clamp:(v,min,max)=>Math.max(min,Math.min(v,max))
});
for(const f of ['typography.js','digitize.js','automatic.js']){
 vm.runInContext(fs.readFileSync(path.join(__dirname,'..',f),'utf8'),context,{filename:f})
}
function grid(){
 const width=800,height=500,bytes=new Uint8ClampedArray(width*height*4).fill(255);
 for(let y of [75,115,155,195]){
  for(let x=211;x<=610;x++){
   if(y===115&&x>380&&x<394)continue;
   const k=(y*width+x)*4;
   bytes[k]=bytes[k+1]=bytes[k+2]=222
  }
 }
 return {width,height,getContext:()=>({getImageData:()=>({data:bytes})})}
}
test('Mode choice changes the CTA and can switch back',()=>{
 const before=controls.chooseLabel.textContent;
 controls.full.checked=true;controls.full.onchange();
 assert.match(controls.chooseLabel.textContent,/自動/);
 controls.full.checked=false;controls.semi.onchange();
 assert.equal(controls.chooseLabel.textContent,before)
});
test('Numerical metrics with CJK units keep the large metric typography',()=>{
 const original=context.inkMetrics;
 context.inkMetrics=()=>({height:42,mid:280});
 try{assert.equal(context.guessRole({text:'175 分鐘'},{px:1.25},{height:675}),'metric')}
 finally{context.inkMetrics=original}
});
test('Grid detector tolerates gaps under a crossing line',()=>{
 const boxes=context.plotCandidates(grid());
 assert.equal(boxes.length,1);
 const b=boxes[0];assert(b.x<211&&b.x+b.w>=611&&b.y<75&&b.y+b.h>195)
});
test('Gray grid without a colored series does not become a chart',()=>{
 assert.throws(()=>context.locateCurve(grid()),/格線|折線/)
});
test('Axis validation rejects inconsistent scales',async()=>{
 context.$('engine').value='eng';
 const numbers=[60,0,12];context.axisNumber=async()=>numbers.shift();
 const lines=[{y:20},{y:70},{y:120}];
 const result=await context.estimatePlot(grid(),{xs:[40,70,100],top:lines[0],bottom:lines[2],lines,l:20,dy:50},{objects:[]},{});
 assert.equal(result,null)
});

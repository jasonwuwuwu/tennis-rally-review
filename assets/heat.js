// Build both density fields in court metres, with one shared intensity scale.
const landings=DATA.filter(r=>!r.net&&r.end&&r.end[1]>=0&&r.end[1]<=11.885&&Math.abs(r.end[0])<=5.485),baseXY=r=>coords(r.end,52,25,316);
let filter=-1,preview=null;
const heats={},charts={},nearDistance=.425;
function computeHeat(){
 const W=440,H=Math.round(W*11.885/10.97),s=W/10.97;
 const field=[new Float32Array(W*H),new Float32Array(W*H)],sigma=.68*s,lim=3.6*sigma;
 let high=0;
 for(const r of landings){
  if(r.k>1)continue;
  const fx=W/2+s*r.end[0],fy=s*r.end[1],t=field[r.k];
  for(let y=Math.max(0,Math.floor(fy-lim));y<Math.min(H,fy+lim);y++){
   const dy=(y+.5-fy)**2;
   for(let x=Math.max(0,Math.floor(fx-lim));x<Math.min(W,fx+lim);x++){
    const dv=(x+.5-fx)**2+dy;
    if(dv<lim*lim)t[y*W+x]+=Math.exp(-dv/(2*sigma*sigma));
   }
  }
 }
 for(let i=0;i<W*H;i++)high=Math.max(high,field[0][i],field[1][i]);
 const c=document.createElement("canvas");c.width=W;c.height=H;
 const d=c.getContext("2d"),im=d.createImageData(W,H),buf=im.data;
 for(const k of [-1,0,1]){
   for(let i=0;i<W*H;i++){
      const a=k===1?0:field[0][i],b=k===0?0:field[1][i];
      // The stronger field determines hue. Keep both colours distinct near a boundary.
      const q=Math.max(a,b),t=Math.sqrt(q/Math.max(high,.01));
      const bh=b>a,p=4*i,blend=Math.min(1,Math.abs(a-b)/Math.max(.01,q)*4);
      buf[p]=bh?11+85*t**2:40+177*t**1.4;
      buf[p+1]=bh?120+117*t:151+104*t;
      buf[p+2]=bh?255:64+13*t;
      buf[p+3]=Math.min(238,265*t**1.22)*(.7+.3*blend);
   }
   d.putImageData(im,0,0);heats[k]=c.toDataURL("image/png");
 }
}
function groupBalls(points){
 // Bound the work for long rallies before applying collision checks.
 const bins=new Map();
 for(const r of points){
  const key=points.length<96?r.id:Math.floor(r.end[0]/.86)+","+Math.floor(r.end[1]/.86);
  if(!bins.has(key))bins.set(key,{x:0,y:0,list:[]});
  const group=bins.get(key);group.list.push(r);group.x+=r.end[0];group.y+=r.end[1];
 }
 const groups=Array.from(bins.values());
 for(const g of groups){g.x/=g.list.length;g.y/=g.list.length}
 while(true){
   let dist=Infinity,ai=-1,bi=-1;
   for(let i=0;i<groups.length;i++)for(let j=i+1;j<groups.length;j++){
      const a=groups[i],b=groups[j],dx=Math.abs(a.x-b.x),dy=Math.abs(a.y-b.y);
      const count=Number(a.list.length>1)+Number(b.list.length>1);
      // A count bubble is wider than a single dot.
      const d=count===2?Math.max(dx/1.42,dy/.97):count===1?Math.hypot(dx/.88,dy/.67):Math.hypot(dx,dy)/nearDistance;
      if(d<dist){dist=d;ai=i;bi=j}
   }
   if(ai===-1||(dist>=1&&groups.length<=23))break;
   const a=groups[ai],b=groups[bi],n=a.list.length,m=b.list.length;
   a.x=(n*a.x+m*b.x)/(n+m);a.y=(n*a.y+m*b.y)/(n+m);a.list.push(...b.list);a.list.sort((u,v)=>u.id-v.id);groups.splice(bi,1);
 }
 return groups;
}
const diamond=([x,y],rad,c)=>'<path d="M'+x+' '+(y-rad)+'l'+rad+' '+rad+' -'+rad+' '+rad+' -'+rad+' -'+rad+'Z" fill="'+c+'" stroke="'+ink+'" stroke-width="2"/>';
function paintHeat(name,mode){
 const svg=$(name),groups=groupBalls(landings.filter(r=>mode<0||r.k===mode));
 charts[name]={svg,mode,groups};
 const floor=court(52,25,316,false),cut=floor.indexOf("<polyline");
 let out=floor.slice(0,cut)+'<image width="316" height="'+(316*11.885/10.97)+'" x="52" y="25" href="'+heats[mode]+'" preserveAspectRatio="none"/><g opacity=".88">'+floor.slice(cut)+'</g>';
 out+=text(210,11,"对方底线",17)+text(210,383,"球网",17);
 for(let k=0;k<groups.length;k++){
   const {x,y,list}=groups[k],p=coords([x,y],52,25,316),a=list[0],col=list.every(t=>t.k===a.k)?a.col:white;
   const ids=list.map(t=>pad(t.id)).join("、");
   const label=list.length===1?"第 "+ids+" 拍 · "+esc(a.type)+" · 距底线 "+a.depth+" 米":list.length<5?"第 "+ids+" 拍落点接近，点按轮看":list.length+" 个相邻落点，点按轮看";
   const symbol=list.length>1?
    '<rect x="'+(p[0]-18)+'" y="'+(p[1]-12)+'" rx="11" width="36" height="24" fill="#092333" stroke="'+col+'" stroke-width="2"/>'+text(...p,list.length>99?"99+":"×"+list.length,list.length>9?14:18,col):
    a.k===1?diamond(p,7.1,col):circ(p,5.8,col,ink,2.1);
   out+='<g class="ballSpot" tabindex="0" role="button" aria-label="'+label+'" data-ids="'+list.map(t=>t.id).join(",")+'"><title>'+label+'</title>'+circ(p,list.length>1?20:10.6,"transparent")+'<g class="symbol">'+symbol+'</g></g>';
 }
 svg.innerHTML=out+'<g class="callout" pointer-events="none"></g>';
 for(const [idx,el] of Array.from(svg.querySelectorAll(".ballSpot")).entries()){
    const g=groups[idx],list=g.list;
    const target=()=>list[(list.indexOf(active)+1)%list.length];
    const go=()=>{preview=null;choose(target().id)};
    el.onclick=go;
    el.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();e.stopPropagation();go()}};
    el.onpointerenter=e=>{if(e.pointerType==="mouse")previewBall(list.includes(active)?active:list[0],list)};
    el.onpointerleave=clearPreview;
    el.onfocus=()=>previewBall(list.includes(active)?active:list[0],list);
    el.onblur=clearPreview;
 }
 // Near misses on small screens resolve to the closest actual marker.
 svg.onclick=e=>{
    if(e.target.closest(".ballSpot"))return;
    const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    const closest=groups.map(g=>{const q=coords([g.x,g.y],52,25,316);return {g,d:Math.hypot(p.x-q[0],p.y-q[1])}}).sort((a,b)=>a.d-b.d)[0];
    if(closest&&closest.d<=Math.min(33,15/svg.getScreenCTM().a)){
       const list=closest.g.list;choose(list[(list.indexOf(active)+1)%list.length].id);
    }
 };
}
function previewBall(r,list=[r]){
 preview=r;
 for(const b of $("rankRows").children)b.classList.toggle("neighbor",list.some(s=>s.id===+b.dataset.go));
 updateSpots();
}
function clearPreview(){
 preview=null;
 for(const b of $("rankRows").children)b.classList.remove("neighbor");
 updateSpots();
}
function routeLabel(p,group,groups){
 let best=null;
 function distance(q,u,v){
   const dx=v[0]-u[0],dy=v[1]-u[1],frac=Math.max(0,Math.min(1,((q[0]-u[0])*dx+(q[1]-u[1])*dy)/(dx*dx+dy*dy||1)));
   return Math.hypot(q[0]-u[0]-frac*dx,q[1]-u[1]-frac*dy);
 }
 for(const side of [-1,1])for(const dy of [0,-18,18,-32,32,-54,54,-81,81]){
  const x=side===1?385:35,y=Math.min(343,Math.max(44,p[1]+dy));
  const end=[x-side*22,y],elbow=[p[0]+side*Math.min(45,Math.abs(end[0]-p[0])*.56),y];
  const l=Math.hypot(elbow[0]-p[0],y-p[1])||1;
  const start=[p[0]+10*(elbow[0]-p[0])/l,p[1]+10*(y-p[1])/l];
  let cost=Math.abs(end[0]-p[0])*.15+Math.abs(y-p[1])*.45;
  for(const g of groups){
    if(g===group)continue;
    const q=coords([g.x,g.y],52,25,316);
    const gap=Math.min(distance(q,start,elbow),distance(q,elbow,end));
    cost+=Math.max(0,(g.list.length>1?26:13)-gap)**2*6;
  }
  if(!best||cost<best.cost)best={cost,x,y,path:[start,elbow,end]};
 }
 return best;
}
function updateSpots(){
 const r=preview||active;
 for(const o of Object.values(charts)){
    const layer=o.svg.querySelector(".callout");
    for(const q of o.svg.querySelectorAll(".identified"))q.classList.remove("identified");
    if((o.mode>=0&&(o.mode!==r.k||r.net))||(r.net&&o.svg!==$("dots"))){layer.innerHTML="";continue}
    if(!r.end){layer.innerHTML="";continue}
    const p=baseXY(r);
    if(r.net){
     layer.innerHTML=circ(p,9,ink,netColor,2)+poly([[p[0]-4,p[1]-4],[p[0]+4,p[1]+4]],netColor,2.5)+poly([[p[0]+4,p[1]-4],[p[0]-4,p[1]+4]],netColor,2.5);continue;
    }
    const group=o.groups.find(g=>g.list.includes(r));
    if(!group){layer.innerHTML="";continue}
    const multi=group.list.length>1,c=r.col;
    const {x,y,path}=routeLabel(p,group,o.groups);
    let html=poly(path,ink,4)+poly(path,c,2.2);
    if(multi){
       o.svg.querySelectorAll(".ballSpot")[o.groups.indexOf(group)].classList.add("identified");
       html+=circ(p,5.4,c,ink,2);
       const near=group.list.length===2?"相邻 "+group.list.map(t=>pad(t.id)).join(" / "):"组内 "+(group.list.indexOf(r)+1)+" / "+group.list.length;
       if(o.groups.length<16)html+='<rect x="132" y="280" width="156" height="35" rx="10" fill="#09202c" opacity=".9"/>'+text(210,297,near,18,white);
    }
    html+=circ(p,10,"none",ink,4)+circ(p,10,"none",c,2.2);
    html+='<rect x="'+(x-23)+'" y="'+(y-15)+'" width="46" height="30" rx="7" fill="'+c+'"/>'+text(x,y,pad(r.id),21,ink);
    layer.innerHTML=html;
 }
}
function drawFilter(mode){
 filter=mode;
 for(const el of document.querySelectorAll("[data-filter]"))el.setAttribute("aria-pressed",String(+el.dataset.filter===filter));
 paintHeat("dots",filter);
 clearPreview();
}
function showShotOnHeat(r){
 if(filter!==-1&&(filter!==r.k||r.net))drawFilter(-1);
 else clearPreview();
}
function initHeat(){
 computeHeat();
 let cards="";
 for(const k of [0,1]){
    const pts=landings.filter(r=>r.k===k),name=k?"反手":"正手",tint=k?back:fore;
    const sum=pts.reduce((s,r)=>s+r.end[1],0);
    const bins=[0,0,0];
    for(const r of pts)bins[r.end[1]<=2?0:r.end[1]<=4?1:2]++;
    const labels=["2 米以内","2 至 4 米","4 米以外"];
    const lines=bins.map((n,j)=>'<div class="zone"><span>'+labels[j]+'</span><i><em style="width:'+n/Math.max(1,pts.length)*100+'%"></em></i><b>'+n+' 球</b></div>').join("");
    cards+='<section class="panel heatCard" style="--tint:'+tint+'"><svg id="heat'+k+'" viewBox="0 0 420 393" aria-label="'+name+'落点热力图"></svg><div class="areaDetail"><div class="areaTitle"><b>'+name+'</b><span>'+pts.length+' 个落点</span></div><small>平均距对方底线</small><strong>'+(pts.length?(sum/pts.length).toFixed(1):"—")+'<i>m</i></strong><div class="zones">'+lines+'</div><div class="scale">稀疏<i class="gradient'+k+'"></i>密集</div></div></section>';
 }
 $("heatCards").innerHTML=cards;
 paintHeat("heat0",0);paintHeat("heat1",1);
 for(const el of document.querySelectorAll("[data-filter]")){
    el.onclick=()=>drawFilter(filter===+el.dataset.filter?-1:+el.dataset.filter);
 }
 for(const b of $("rankRows").children){
   const r=DATA[+b.dataset.go-1];if(!r)continue;
   b.onpointerenter=e=>{if(e.pointerType==="mouse")previewBall(r)};
   b.onpointerleave=clearPreview;
   b.onfocus=()=>previewBall(r);
   b.onblur=clearPreview;
 }
 drawFilter(-1);
}

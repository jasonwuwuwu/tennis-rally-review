let perspective=location.hash!=='#top';
const num=x=>Number.isFinite(x);
function at(m,s){
 if(m.path){
   let f=clip(s,0,1)*(m.path.length-1),i=Math.floor(f),a=m.path[i],b=m.path[i+1]||a;
   return a.map((x,k)=>x+(b[k]-x)*(f-i))
 }
 const mix=(x,y)=>x+(y-x)*s;
 return [mix(m.start[0],m.end[0]),mix(m.start[1],m.end[1]),num(m.z0)?mix(m.z0,.033)+m.curve*s*(1-s):0]
}
const fmtMetric=(v,unit='m')=>num(v)?v.toFixed(1)+'<i>'+unit+'</i>':'—';
function initPlots(){
 const map=$('map');
 map.hidden=perspective;map.toggleAttribute('hidden',perspective);$('parallel').hidden=!perspective;
 map.setAttribute('viewBox','0 0 230 465');map.setAttribute('aria-label','俯视球路');
 map.innerHTML=court(31,32,168,true)+text(115,12,'对方底线',17)+text(115,452,'击球方',17)+text(14,214,'网',13)+'<g id="liveLayer"></g>';
 $('above').setAttribute('aria-pressed',!perspective);$('depth3').setAttribute('aria-pressed',perspective)
}
function worldView(r,i){
 const m=r.model,c=r.col,t=clip((i-r.h)/Math.max(1,r.b-r.h),0,1);
 const to=p=>coords(p,31,32,168);
 let map='',side='';
 const spark=(q,end=false)=>circ(q,end?12:8.4,'none',end?c:white,2)+circ(q,5.8,c,ink,1.8);
 const dashed='stroke-dasharray="5 6" opacity=".48"';
 const ready=m&&(m.path||num(m.z0));
 if(m){
   const samples=Array.from({length:65},(_,j)=>at(m,j/64)),live=samples.slice(0,Math.ceil(t*64));live.push(at(m,t));
   const point=live.at(-1);
   map+=poly(samples.map(to),c,perspective?3.1:2.5,dashed);
   if(i>=r.h)map+=poly(live.map(to),ink,6)+poly(live.map(to),c,perspective?4.6:3.1)+circ(to(samples[0]),4,c,ink,1.5)+spark(to(point),t>=1);
   if(ready){
    const maxZ=Math.max(2.15,...samples.map(p=>p[2]*1.08)),s=82/maxZ;
    const length=Math.max(25.8,m.start[1]+.75),endY=Math.min(0,m.end[1]-.6),x=y=>15+(length-y)*390/(length-endY),net=x(11.885);
    const pp=p=>[x(p[1]),94-p[2]*s],nt=94-(m.net||.914)*s;
    side+=poly([[15,94],[407,94]],'#86a7b8',1.2)+poly([[15,53],[407,53]],'#355066',1,'stroke-dasharray="3 6"')+poly([[15,12],[407,12]],'#355066',1,'stroke-dasharray="3 6"');
    side+=poly([[net,nt],[net,94]],'#b6d5e1',2.5)+poly([[net-5,nt],[net+5,nt]],white,3);
    side+=text(32,113,'击球方',16)+text(net,113,'球网',16)+text(394,113,'对方',16);
    side+=poly(samples.map(pp),c,2.7,dashed);
    if(num(m.gap))side+=poly([[net,nt],[net,nt-s*m.gap]],c,1.4,'stroke-dasharray="2 4"');
    if(i>=r.h)side+=poly(live.map(pp),c,3.1)+spark(pp(point),t>=1)
   }
 }else if(r.end){
   const p=to([r.end[0],r.end[1],0]);map+=i>=r.b?spark(p,true):circ(p,6,'none',c,1.5)
 }
 if(perspective)drawProAngle(r,i);
 if(!perspective)$('liveLayer').innerHTML=map;
 const message=r.net?'触网，无对场首跳':r.aerial?'落地前被截击':!r.end?(r.missing||'首跳未定位'):!m?'击球站位不清':!ready?'仅地面投影':'';
 $('pathHint').textContent=message;
 $('graph').innerHTML=side||text(210,50,!r.end?(r.missing||'缺少首跳，无法重建侧视弧线'):!m?'缺少起点，无法重建侧视弧线':'触球高度不确定，保留地面球路',17);
 $('flight').textContent=S.empty?'—':i<r.h?'来球':((S.timeTicks?(S.timeTicks[Math.min(S.frames-1,i)]-S.timeTicks[r.h]):(i-r.h)*(S.timeScale||1))/S.fps).toFixed(2)+' s'
}
for(const id of ['above','depth3'])$(id).onclick=()=>{perspective=id==='depth3';initPlots();worldView(active,frame)};


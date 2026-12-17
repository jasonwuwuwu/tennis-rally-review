const clip=(v,a,b)=>Math.min(Math.max(v,a),b),byKind=()=>document.body.classList.contains('simple');
const zx=$('zoomView').getContext('2d',{alpha:false}),cuts=new Set(S.cuts),geometry=S.extent;
// Both layouts read the same source element and timeline.
const icons={play:'<svg viewBox="0 0 24 24"><path d="M6 3l15 9-15 9z"/></svg>',pause:'<svg viewBox="0 0 24 24"><path d="M5 4h5v16H5zM14 4h5v16h-5z"/></svg>'};
let wide=false,framing=null,frame=-1,active=DATA[S.opening-1]||DATA[0],ready=false;
let playing=false,running=false,speed=.5,seeking=null,slow=false,goTimer=0,phase='',mode='pro';
const refs=new Map();
const headAvailable=DATA.some(r=>r.racket?.length>1);
const wristAvailable=DATA.some(r=>r.wrist?.length>1);
const speedKind=DATA.some(r=>num(r.rate))?'rate':DATA.some(r=>num(r.wristSpeed))?'wristSpeed':'speed';
const unit=speedKind==='rate'?S.unit:'km/h',speedText=speedKind==='rate'?'拍头':speedKind==='wristSpeed'?'腕部':'球';
const labelNote=speedKind==='rate'?'拍头投影均速':speedKind==='wristSpeed'?'腕部相对速度':'球员移动估计';
const links=[[0,1],[0,2],[1,3],[2,4],[3,5],[0,6],[1,7],[6,7],[6,8],[7,9],[8,10],[9,11]];
function line(g,ps,color,n=2,dashed=false){
 if(ps.length<2)return;
 g.save();g.lineCap=g.lineJoin='round';if(dashed)g.setLineDash([n*2,n*2.25]);
 g.beginPath();g.moveTo(...ps[0].slice(0,2));for(let a of ps.slice(1))g.lineTo(a[0],a[1]);
 g.lineWidth=n*1.78;g.strokeStyle='#081521ce';g.stroke();g.lineWidth=n;g.strokeStyle=color;g.stroke();g.restore()
}
function disk(g,x,y,r,color,filled=true){
 g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.strokeStyle=ink;g.lineWidth=r*.52;g.stroke();if(filled){g.fillStyle=color;g.fill()}else{g.strokeStyle=color;g.lineWidth=r*.28;g.stroke()}
}
function drawOn(g,r,i,box,w,h,src,zoom=false){
 const [ax,ay,aw,ah]=geometry,[x,y,bw,bh]=box;
 const factor=Math.min(w/bw,h/bh);
 const unit=clip((zoom?3.6:3.8)/factor,.58,5);
 g.save();g.setTransform(1,0,0,1,0,0);g.fillStyle='#091724';g.fillRect(0,0,w,h);
 g.translate((w-factor*bw)/2,(h-factor*bh)/2);g.scale(factor,factor);g.translate(-x,-y);
 g.beginPath();g.rect(ax,ay,aw,ah);g.clip();
 g.drawImage(src,ax,ay,aw,ah);
 let pose=S.poses[i]?.[r.side];
 if($('pose').checked&&pose?.length){
   for(let [a,b] of links)if(pose[a]&&pose[b])line(g,[pose[a],pose[b]],b>6?r.col:white,unit);
   for(let j=0;j<pose.length;j++)if(pose[j])disk(g,pose[j][0],pose[j][1],unit*1.42,j>6?r.col:white)
 }
 const head=r.racket?.length?r.racket:r.wrist;
 if($('headTrack').checked&&head?.length){
   let pts=head.filter(q=>q[0]<=i),n=pts.length,observed=r.racket.length>0;
   const path=pts.map(q=>q.slice(1));
   if(n>0&&i>=head[0][0]){
     line(g,path,orange,unit*1.8,!observed);
     for(let j=0;j<n;j+=Math.max(1,Math.floor(n/5)))disk(g,...path[j].slice(0,2),unit*1.52,orange);
     if(n>1){
       let [a,b]=path[n-2],[u,z]=path[n-1],theta=Math.atan2(z-b,u-a),len=unit*5;
       if(Math.hypot(z-b,u-a)>unit*1.8)line(g,[[u-len*Math.cos(theta-.55),z-len*Math.sin(theta-.55)],[u,z],[u-len*Math.cos(theta+.55),z-len*Math.sin(theta+.55)]],orange,unit*1.6)
     }
   }
 }
 if($('trace').checked){
   let point=S.balls[i],a=i<r.h?Math.max(r.a,i-Math.ceil(S.fps*.33)):r.h;
   const c=i<r.h?white:r.col;
   g.save();
   let radius=zoom?unit*4.9:unit*4;
   if(point){
     g.beginPath();g.rect(0,0,1280,720);g.moveTo(point[0]+radius*.91,point[1]);g.arc(point[0],point[1],radius*.91,0,2*Math.PI);g.clip('evenodd')
   }
   let ps=[],dashed=false;
   function dump(){if(ps.length>1)line(g,ps,c,unit*1.4,dashed);ps=[]}
   for(let j=a;j<=i;j++){
     let now=S.balls[j],prev=S.balls[j-1];
     if(!now||!prev||j===a||cuts.has(j)||Math.hypot(now[0]-prev[0],now[1]-prev[1])>Math.max(48,4200/S.fps)){dump();continue}
     let dash=!!(now[2]||prev[2]);
     if(dash!==dashed)dump();
     if(!ps.length)ps.push(prev);
     ps.push(now);dashed=dash
   }
   dump();g.restore();
   if(point)disk(g,point[0],point[1],radius,i===r.h?white:c,false)
 }
 g.restore()
}
function primaryBox(r){
 const [x,y,w,h]=geometry;
 if(byKind()||wide||w/h<.72||S.empty)return geometry;
 const actor=S.poses[r.h]?.[r.side]?.filter(Boolean)||[];
 const values=actor.map(v=>v[0]);if(r.focal)values.push(r.focal[0]);
 for(let q of r.racket||[])values.push(q[1]);
 for(let j=r.h;j<=r.b;j++)if(S.balls[j])values.push(S.balls[j][0]);
 let left=values.length?Math.min(...values):x+w*.38,right=values.length?Math.max(...values):x+w*.62;
 let cw=Math.min(w,Math.max(h*.5625,(right-left)*1.10+24));
 return [clip((left+right-cw)*.5,x,x+w-cw),y,cw,h]
}
function drawMain(r,i){
 const box=primaryBox(r);
 const w=byKind()?Math.min(1680,Math.max(640,Math.round(geometry[2]*1.25))):720,h=byKind()?Math.round(w*geometry[3]/geometry[2]):1280;
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
 drawOn(ctx,r,i,box,w,h,v);
 if(byKind())return;
 const d=i-r.h,inRange=Math.abs(d)<=Math.max(3,Math.round(.17*S.fps));
 const still=refs.get(r.id);
 if(!inRange&&still?.complete&&still.naturalWidth>0)drawOn(zx,r,r.h,r.box,1074,825,still,true);
 else drawOn(zx,r,i,r.box,1074,825,v,true);
 $('zoomFrame').textContent=!inRange&&still?'触球参考':!d?'触球':d<0?'触球前 '+(-d)+' 帧':'触球后 '+d+' 帧'
}
function rpmText(r){
 const q=r.rpm;
 if(!q||!num(q[0])||!num(q[1]))return '';
 return q[0]===q[1]?String(q[0]):q[0]+'–'+q[1]
}
function rpmCaption(r){return r.rpmMode==='supplied'?'转速记录':'转速估计'}
function summaryCards(){
 const leaders=new Set(),max=Math.max(1,...DATA.map(r=>r[speedKind]||0));
 $('swingUnit').textContent='估计 · '+unit;$('headLabel').textContent=speedText+'速度';
 $('speedLabel').textContent=labelNote;
 document.documentElement.style.setProperty('--rate-unit','" '+unit+'"');
 const titles=[];
 for(const [k,label]of ['正手','反手'].entries()){
   const all=DATA.filter(r=>r.k===k),valid=all.filter(r=>num(r[speedKind])).sort((a,b)=>b[speedKind]-a[speedKind]),top=valid[0];
   if(top)leaders.add(top.id);
   const avg=valid.length?Math.round(valid.reduce((a,r)=>a+r[speedKind],0)/valid.length):0;
   titles.push('<button class="scorecard" style="--tint:'+(k?back:fore)+'" '+(top?'data-go="'+top.id+'"':'disabled')+'><b>'+label+'最快</b><span class="numtop">'+(top?'第 '+pad(top.id)+' 拍':'暂无估值')+'</span><strong>'+(top?Math.round(top[speedKind]):'—')+'</strong><small>'+all.length+' 拍'+(top?' · 均值 '+avg:'')+'</small></button>')
 }
 $('tops').innerHTML=titles.join('');
 let compact=matchMedia('(max-width:989px)');
 function relocate(){if(compact.matches)$('compact').append($('tops'));else document.querySelector('.boardtitle').after($('tops'))}
 relocate();compact.addEventListener('change',relocate);
 $('rankRows').innerHTML=DATA.map(r=>{
   const v=r[speedKind],best=leaders.has(r.id);
   return '<button class="rankrow'+(best?' best':'')+'" data-go="'+r.id+'" style="--tint:'+r.col+'"><span class="idx">'+pad(r.id)+'</span><span class="type">'+esc(r.type)+'</span><span class="seg"><span class="bar"><i style="width:'+((v||0)/max*100)+'%"></i></span><b>'+(num(v)?Math.round(v):'—')+'</b><em>'+(best?'★':'')+'</em></span><span>'+(r.speed||'—')+'</span><span>'+(r.net?'触网':num(r.depth)?r.depth.toFixed(1)+' m':'—')+'</span><span class="spinValue" title="'+esc(r.rpmSource||r.why)+'">'+esc(r.spin==='证据不足'?'难判断':r.spin)+(rpmText(r)?'<small>'+rpmText(r)+'</small>':'')+'</span></button>'
 }).join('');
 $('quickRail').innerHTML=DATA.map(r=>'<button data-go="'+r.id+'" style="--tint:'+r.col+'">'+pad(r.id)+'  '+esc(r.type)+'</button>').join('');
 $('notes').innerHTML=DATA.map(r=>'<article class="note" style="--tint:'+r.col+'"><button class="thumb" data-go="'+r.id+'"><canvas width="360" height="276" id="img'+r.id+'"></canvas><span>'+icons.play+'</span></button><div class="idblock"><b>'+pad(r.id)+'　'+esc(r.type)+'</b><small class="miniRate">'+(num(r[speedKind])?speedText+'约 '+r[speedKind]+' '+unit:'速度未估算')+'</small><small>原片 '+r.hit.toFixed(2)+' s</small><small>'+esc(r.knee)+'</small></div><div class="reason"><h3>'+esc(r.spin)+'</h3><div class="rpmNote">'+rpmCaption(r)+'　'+(rpmText(r)?rpmText(r)+' rpm':'暂缺')+'</div><p>'+esc(r.why)+'</p><p class="rpmBasis">'+esc(r.rpmSource||'')+'</p></div><div class="review"><p>'+esc(r.obs)+'</p><p><b>下一球　</b>'+esc(r.tip)+'</p></div></article>').join('');
 for(let r of DATA)if(r.still){
  let img=new Image();refs.set(r.id,img);
  img.onload=()=>{
   const c=$('img'+r.id);
   drawOn(c.getContext('2d'),r,r.h,r.box,c.width,c.height,img,true);
   if(r===active&&ready&&!v.seeking)drawMain(r,frame)
  };img.src='data:image/jpeg;base64,'+r.still
 }
 document.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>choose(+b.dataset.go));
 document.querySelectorAll('.up').forEach(b=>b.onclick=()=>window.scrollTo(0,0))
}
function refresh(){
 const r=active,m=r.model||{};
 $('focusLabel').title=r.racket.length?'按拍框标记回看':'放大触球区域，轨迹为持拍腕参考';
 document.documentElement.style.setProperty('--c',r.col);
 $('number').textContent=pad(r.id);$('hand').textContent=r.type;$('spin').textContent=(r.knee?r.knee+' · ':'旋转推测 · ')+r.spin;
 $('index').textContent=pad(r.id)+' / '+pad(DATA.length);$('prev').disabled=r.id===1;$('next').disabled=r.id===DATA.length;
 $('peak').innerHTML=fmtMetric(m.peak);$('depth').innerHTML=fmtMetric(r.depth);$('gap').innerHTML=fmtMetric(m.gap);
 $('swingValue').innerHTML=speedKind==='speed'?fmtMetric(r.run[r.side],'km/h'):num(r[speedKind])?r[speedKind]+'<i>'+unit+'</i>':'—';
 $('pace').innerHTML=r.speed?r.speed+'<i>km/h</i>':'—';$('pace').title=r.speed?'首跳前水平平均球速估计':r.missing;
 $('screen').classList.toggle('farPlayer',r.side===1);
 const rpm=rpmText(r),cap=rpmCaption(r);
 $('rpmRange').textContent=rpm||'—';$('spinRpm').firstElementChild.textContent=cap;
 $('spinRpm').classList.toggle('unreliable',!rpm);
 $('spinRpm').title=r.rpmSource||'';
 $('rpmLabel').textContent=(rpm?(r.rpmComponent||cap):'转速估计')+' · rpm';
 $('spinText').textContent=rpm||'暂缺';$('spinText').classList.toggle('unreliable',!rpm);
 $('spinText').title=r.rpmSource||r.why;$('shotTag').textContent='第 '+pad(r.id)+' 拍';$('observed').textContent=r.obs;$('suggest').textContent=r.tip;
 $('land').textContent=r.net?'触网':r.end?'落地':r.aerial?'被截':'末帧';$('cross').disabled=!num(m.cross);
 $('focusLabel').textContent=r.racket.length?'拍头特写':r.wrist.length?'挥拍特写':'触球特写';
 $('progress').min=r.a;$('progress').max=r.b;
 $('speedNow').innerHTML=r.speed?r.speed+'<small> km/h</small>':'<small>'+esc(r.missing)+'</small>';
 for(let p of [0,1]){
   const q='AB'[p];$('name'+q).textContent=S.players[p];
   $('speed'+q).textContent=num(r.run[p])?(S.angle==='low'?'横移 ':'跑速 ')+r.run[p].toFixed(1)+' km/h':p?'远端':'近端'
 }
 for(let b of document.querySelectorAll('#rankRows button,#quickRail button'))b.setAttribute('aria-current',String(+b.dataset.go===r.id));
 const host=byKind()?$('quickRail'):$('rankRows'),b=host.querySelector('[aria-current=true]');
 if(b){const a=host.getBoundingClientRect(),d=b.getBoundingClientRect();if(d.bottom>a.bottom||d.top<a.top)host.scrollTop+=d.top-a.top-30;if(d.left<a.left||d.right>a.right)host.scrollLeft+=d.left-a.left-20}
 $('heatHint').textContent=r.net?'本拍触网':r.end?(r.depth<0?'本拍长出底线':''):'本拍首跳不清';
 $('framing').hidden=byKind()||geometry[2]/geometry[3]<.72;
 $('framing').textContent=wide?'跟随':'全景';
 if(S.empty){
   $('number').textContent='';$('spin').textContent='';$('index').textContent='0 拍';$('prev').disabled=$('next').disabled=true;
   $('shotTag').textContent='原片';$('focusLabel').textContent='原片参考';$('focusLabel').title='未定位到可靠触球';
   $('framing').hidden=true;$('heatHint').textContent='暂无落点'
 }
 showShotOnHeat(r)
}


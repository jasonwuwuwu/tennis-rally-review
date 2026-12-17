// Shared camera for the live film, the professional panel and the comparison replay.
const game=S.film, team=['#d4fa70','#6edbfa'],navy='#081520',paper='#f2f8f8',muted='#aec3cd',wood='#ffb66d',panel='#102531',divider='#2b4654';
const dec=(v,n=0)=>Number.isFinite(v)?v.toFixed(n):'—';
function box(g,x,y,w,h,color,rad=0){
 g.fillStyle=color;
 if(!rad){g.fillRect(x,y,w,h);return}
 g.beginPath();g.roundRect(x,y,w,h,rad);g.fill()
}
function label(g,x,y,t,size,col=paper,bold=false,align='left',max=2000){
 g.save();g.fillStyle=col;g.textBaseline='middle';g.textAlign=align;
 const family='"Segoe UI","Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif';
 const set=z=>g.font=(bold?'700 ':'400 ')+z+'px '+family;
 set(size);const n=g.measureText(t).width;
 if(n>max)set(Math.max(size*.71,size*max/n));
 g.fillText(t,x,y,max);g.restore()
}
function oval(g,p,rx,ry,color,line=0){
 g.beginPath();g.ellipse(p[0],p[1],rx,ry,0,0,Math.PI*2);
 if(line){g.lineWidth=line;g.strokeStyle=color;g.stroke()}else{g.fillStyle=color;g.fill()}
}
function stroke(g,ps,c,width=2,dash=null,fill=false){
 if(ps.length<2)return;
 g.beginPath();g.moveTo(ps[0][0],ps[0][1]);for(let i=1;i<ps.length;i++)g.lineTo(ps[i][0],ps[i][1]);
 if(fill){g.closePath();g.fillStyle=c;g.fill();return}
 g.lineCap='round';g.lineJoin='round';g.lineWidth=width;g.strokeStyle=c;
 if(dash)g.setLineDash(dash);g.stroke();if(dash)g.setLineDash([])
}
const rule=(g,x,y,x1,y1,col=divider,width=2)=>stroke(g,[[x,y],[x1,y1]],col,width);
function localDraw(g,x,y,w,h,f){
 g.save();g.beginPath();g.rect(x,y,w,h);g.clip();g.translate(x,y);f();g.restore()
}
const shotUV=([u,v])=>[(u-.5)*8.23,(.5-v)*23.77,0];
function camera3D(w,h,yaw=59,tilt=24,dist=39){
 const ay=yaw*Math.PI/180,el=tilt*Math.PI/180,a=Math.sin(ay),b=Math.cos(ay),c=Math.sin(el),d=Math.cos(el);
 let k=dist,cx=0,cy=0;
 function P(q){
   let x=q[0],y=q[1]+.5,z=(q[2]||0)-.4,r=a*x-b*y,m=k/Math.max(.1,dist-r*d-z*c);
   return [cx+(b*x+a*y)*m,cy+(r*c-z*d)*m]
 }
 const test=[];
 for(let s of [-1,1])for(let t of [-1,1])test.push(P([s*7.45,t*17.45,0]),P([s*5.6,t*(t===1?15.5:16.2),3.5]));
 const xs=test.map(p=>p[0]),ys=test.map(p=>p[1]),minX=Math.min(...xs),minY=Math.min(...ys),maxX=Math.max(...xs),maxY=Math.max(...ys);
 let fit=Math.min(.96*w/(maxX-minX),.93*h/(maxY-minY));
 k*=fit;cx=w*.5-fit*(minX+maxX)/2;cy=h*.475-fit*(minY+maxY)/2;
 return P
}
function stadiumBase(g,P,w,h){
 let grad=g.createLinearGradient(0,0,0,h);grad.addColorStop(0,'#0a1b29');grad.addColorStop(1,'#102d3a');box(g,0,0,w,h,grad);
 const k=w/1200,L=(ps,c,n)=>stroke(g,ps.map(P),c,n*k),tile=(a,b,z,color,outline=null)=>{
   const pts=[[-a,-b,z],[-a,b,z],[a,b,z],[a,-b,z],[-a,-b,z]];
   stroke(g,pts.map(P),color,1,null,true);if(outline)L(pts,outline,2.5)
 };
 for(let i=-18;i<=18;i+=3){L([[i,-26,-.4],[i,26,-.4]],'#153340',1);L([[-18,i,-.4],[18,i,-.4]],'#153340',1)}
 tile(7.25,17.25,-.31,'#061824');tile(7.25,17.25,-.12,'#153b43');tile(7.25,17.25,0,'#1b525a','#2f6970');
 tile(5.485,11.885,0,'#153d56','#bedbe1');tile(4.115,11.885,0,'#1c5069');tile(4.115,6.4,0,'#205977');
 for(let s of [-1,1]){
   L([[s*4.115,-11.885,0],[s*4.115,11.885,0]],'#a1cbd7',2.5);
   L([[-4.115,s*6.4,0],[4.115,s*6.4,0]],'#b2d4dd',2.4);
   L([[0,11.885*s,0],[0,11.62*s,0]],'#deeff3',3)
 }
 L([[0,-6.4,0],[0,6.4,0]],'#b2d4dd',2.6);
 const rim=Array.from({length:43},(_,i)=>{let a=(i-21)/21;return [a*6.35,0,.914+.156*a*a]});
 const low=rim.map(q=>[q[0],0,0]);
 stroke(g,[...rim,...low.slice().reverse()].map(P),'#061724c0',0,null,true);
 rim.forEach((pt,i)=>L([low[i],pt],'#274553',1));
 for(let ratio of [.25,.5,.75])L(rim.map(p=>[p[0],0,p[2]*ratio]),'#2b4955',1);
 for(let i of [0,42]){L([low[i],rim[i]],'#03131c',10);L([low[i],rim[i]],'#75919e',3)}
 L(rim,'#eaf7fa',3.5);L([low[21],rim[21]],'#b7d3dd',2);
}
const stampCourt=document.createElement('canvas');stampCourt.width=1092;stampCourt.height=534;
const fixedView=camera3D(1092,534);
stadiumBase(stampCourt.getContext('2d'),fixedView,1092,534);
function stageGame(g,x,y,width,height,f,j,past=null,motion=null){
 localDraw(g,x,y,width,height,()=>{
   let w=1092,h=534,P=fixedView;
   if(motion===null){g.scale(width/w,height/h);g.drawImage(stampCourt,0,0)}
   else{
    w=1280;h=536;g.scale(width/w,height/h);
    const a=.5-.5*Math.cos(Math.PI*motion);
    P=camera3D(w,h,49+28*a,28-14*a,42);stadiumBase(g,P,w,h)
   }
   const factor=w/1200,ellipse=(p,x,y,c,line=0)=>oval(g,p,x*factor,y*factor,c,line*factor);
   for(let side of [0,1]){
    const p=game.runs[side][f];if(!p)continue;
    const q=P(shotUV(p));ellipse(q,19,9,navy);ellipse(q,17,7,team[side],4)
   }
   if(!DATA.length)return;
   for(let index of past===null||past===j?[j]:[past,j]){
    const r=DATA[index],row=game.rows[index];if(!r||f<r.h)continue;
    const tint=team[r.side],previous=index!==j;
    let last=Math.min(f,(DATA[index+1]?.h??game.tail+1)-1,r.b+Math.round(S.fps*.62)),view=[],ground=[];
    if(!game.isReference)last=Math.min(last,r.b);
    const flush=()=>{
      if(view.length===0)return;
      if(previous){stroke(g,view,navy,9*factor);stroke(g,view,tint+'99',4.7*factor)}
      else{
        stroke(g,ground,'#0f3443',5*factor);stroke(g,ground,tint+'b0',2.8*factor,[10,8]);
        for(let i=.18;i<.98;i+=.105){
         let a=Math.floor(i*(view.length-1)),v=view[a],p=ground[a];
         if(Math.hypot(v[0]-p[0],v[1]-p[1])>27*factor)stroke(g,[v,p],tint+'56',1.1*factor)
        }
        stroke(g,view,navy,12*factor);stroke(g,view,tint,7*factor);
        ellipse(view[0],8,8,navy);ellipse(view[0],5,5,tint)
      }
      view=[];ground=[]
    };
    for(let t=r.h;t<=last;t++){
      const pt=game.xyz[t];if(!pt){flush();continue}
      view.push(P(pt));ground.push(P([pt[0],pt[1],0]))
    }
    flush();
    if(!game.xyz[r.h]&&r.model?.start&&!num(r.model.z0)&&!r.model.path&&r.end){
      const sign=1-2*r.side,to=z=>P([z[0]*sign,(11.885-z[1])*sign,0]);
      const a=to(r.model.start),b=to(at(r.model,clip((f-r.h)/Math.max(1,r.b-r.h),0,1)));
      stroke(g,[a,b],tint,4*factor,[13,10])
    }
    if(row.bounce&&f>=row.bounce[0]){
      const v=P(shotUV(row.bounce.slice(1)));ellipse(v,23,11,navy,8);ellipse(v,23,11,tint,4);ellipse(v,11,5,tint)
    }
   }
   const pt=game.xyz[f];
   if(pt){
      const p=P(pt),floor=P([pt[0],pt[1],0]);
      if(Math.hypot(p[0]-floor[0],p[1]-floor[1])>16*factor){
        ellipse(floor,13,6,'#061822');ellipse(floor,11,5,'#c9f4ee',2.5);stroke(g,[p,floor],paper,2*factor,[7,6])
      }
      ellipse(p,16,16,navy);ellipse(p,13,13,paper);ellipse(p,10,10,'#f7fc70');ellipse([p[0]-3,p[1]-3],3,3,paper)
   }
 })
}
// The mini-map always uses the actual A/B ends of the court, independent of who hits.
function sideMap(g,x,y,w,h,f,j,pro=false){
 localDraw(g,x,y,w,h,()=>{
  g.scale(w/400,h/364);
  const place=(u,v)=>[200+146*(u-.5),89+207*v];
  const x0=127,x1=273,net=192.5,fg='#b6ccd4';
  box(g,101,89,198,207,'#173b48');g.lineWidth=2;g.strokeStyle='#8dabb7';g.strokeRect(101,89,198,207);
  box(g,x0,89,146,207,'#1b4856');g.strokeStyle=fg;g.strokeRect(x0,89,146,207);
  for(let a of [137,248])rule(g,x0,a,x1,a,'#a1c1c8');
  rule(g,200,137,200,248,'#a1c1c8');rule(g,87,net,313,net,paper,3);
  label(g,pro?5:22,26,'跑位与落点',pro?28:22,paper,true);
  stroke(g,[[231,16],[224,29],[238,29]],muted,1,null,true);label(g,246,22,'球员',pro?20:16,muted);
  oval(g,[314,22],5,5,muted);label(g,327,22,'落点',pro?20:16,muted);
  let clusters=new Map(),focus=null;
  for(let k=0;k<=j&&k<game.rows.length;k++){
    let row=game.rows[k],b=row.bounce;if(!b||b[0]>f)continue;
    const q=place(b[1],b[2]);if(q[1]<=42||q[1]>=351||q[0]<22||q[0]>378)continue;
    if(k===j)focus=[q,row.side];
    else clusters.set(Math.round(q[0]/9)+'_'+Math.round(q[1]/9)+'_'+row.side,[q,row.side])
  }
  for(let [q,side]of clusters.values()){oval(g,q,6,6,team[side]);oval(g,q,6,6,navy,1.6)}
  if(focus){
   let [p,who]=focus,c=team[who],tx=p[0]<200?50:350;
   rule(g,...p,tx,p[1],c);oval(g,p,14,14,c,2);oval(g,p,8,8,c);oval(g,p,8,8,navy,2);
   const dw=Math.max(20,pad(j+1).length*7);box(g,tx-dw,p[1]-15,dw*2,30,c,6);label(g,tx,p[1],pad(j+1),18,navy,true,'center')
  }
  for(let side of [0,1]){
   let a=game.runs[side],pts=[];
   for(let i=Math.max(0,f-Math.round(.9*S.fps));i<=f;i++){
    let q=a[i];if(!q||cuts.has(i))pts=[];
    if(q){let p=place(q[0],q[1]);if(p[1]<41||p[1]>353||p[0]<10||p[0]>390)pts=[];else pts.push(p)}
   }
   if(!pts.length)continue;
   let [u,v]=pts.at(-1),sg=side?-1:1,c=team[side];
   stroke(g,pts,navy,6);stroke(g,pts,c,2.5);
   let triangle=[[u,v-sg*11],[u-9,v+sg*7],[u+9,v+sg*7],[u,v-sg*11]];
   stroke(g,triangle,navy,5);stroke(g,triangle,c,1,null,true)
  }
 })
}
function drawProAngle(r,i){
 const c=$('proPitch'),g=c.getContext('2d');box(g,0,0,c.width,c.height,panel);
 stageGame(g,0,0,1092,534,i,r.id-1);
 const b=$('proRun'),a=b.getContext('2d');box(a,0,0,b.width,b.height,panel);
 sideMap(a,0,0,800,728,i,r.id-1,true)
}

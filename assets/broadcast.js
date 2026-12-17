// The compact mode is one continuous programme, drawn from the same video and measurements.
const stage=$('broadcast'),filmPen=stage.getContext('2d',{alpha:false}),F=S.fps;
const paceCeiling=Math.max(1,...game.peaks.filter(num));
function titleStrip(g,f,j,before){
 box(g,0,0,1680,102,navy);
 for(let side of [0,1]){
  let x=side*1120,c=team[side],row=game.runs[side][f],v=row?.[2];
  box(g,x+31,23,48,54,c,10);label(g,x+55,50,'AB'[side],29,navy,true,'center');
  label(g,x+98,35,S.players[side],33,c,true,'left',232);
  label(g,x+99,70,game.low?'横移估算':'跑速估算',18,muted);
  label(g,x+432,48,dec(v,1),49,paper,true,'right',133);label(g,x+448,49,'km/h',22,muted);
  let left=x+340;rule(g,left,84,x+508,84);
  if(num(v)){
   let turns=[];const py=q=>84-12*Math.min(1,q/paceCeiling);
   for(let i=f;i>=Math.max(0,f-2*F);i-=Math.max(1,Math.round(F/30))){
     let a=game.runs[side][i]?.[2];if(!num(a))break;
     turns.push([x+508-168*(f-i)/(2*F),py(a)]);if(cuts.has(i))break
   }
   stroke(g,turns,c,2);oval(g,[x+508,py(v)],3.4,3.4,c)
  }
 }
 rule(g,560,17,560,84);rule(g,1119,17,1119,84);
 oval(g,[638,50],22,22,wood);
 g.save();g.clip();g.lineWidth=3.3;g.strokeStyle=navy;
 for(let pos of [[610,39],[665,61]]){g.beginPath();g.arc(...pos,23,0,Math.PI*2);g.stroke()}g.restore();
 label(g,679,35,'球速估算',32,wood,true);label(g,680,70,'首跳前水平均速',18,muted);
 label(g,977,49,before?'—':dec(DATA[j]?.speed),55,wood,true,'right',139);label(g,992,50,'km/h',22,muted);
}
function filmInfo(g,f,j,phase,full){
 const r=DATA[j],row=game.rows[j],s=r?.side??0,c=team[s],pre=!r||f<r.h,rep=phase!=='match';
 const state=!r?'原片回看':phase==='hold'?'击球定格':rep?'半速回看':pre?'准备击球':f-r.h<.19*F?'触球时刻':r.net&&f>=r.b?'触网':f>r.b+F*.45?'回位':'回合追踪';
 box(g,1280,102,400,720,panel);
 label(g,1302,130,(r?pad(r.id):'00')+' / '+pad(DATA.length),22,c,true,'left',100);label(g,1401,130,state,19,muted);
 label(g,1657,130,r?'AB'[s]+'  '+row.stroke:'—',24,c,true,'right',162);
 label(g,1302,174,'水平距离',17,muted);label(g,1382,174,(pre?'—':dec(row.metres,1))+' m',22,paper,true,'left',98);
 label(g,1488,174,'飞行',17,muted);label(g,1657,174,(pre||r.net?'—':dec(r.duration,2))+' s',22,paper,true,'right');
 rule(g,1302,202,1658,202);
 if(full){
    label(g,1298,220,'同步原画',22,paper,true);label(g,1658,220,'0.5×',19,muted,true,'right')
 }else{
   label(g,1301,231,'球路透视',22,paper,true);
   const floorOnly=r?.model&&!r.model.path&&!num(r.model.z0);
   label(g,1658,231,floorOnly?'地面投影':'单机位示意',17,muted,false,'right');
   stageGame(g,1298,257,364,178,f,j)
 }
 rule(g,1302,452,1658,452);
 sideMap(g,1280,458,400,364,f,j);
 box(g,0,822,1680,122,navy);rule(g,610,847,610,912);
 const prefix=[S.title,S.date].filter(Boolean).join('    /    ');
 let sub=[game.score,game.source||'单机位估算'].filter(Boolean).join('   /   ');
 let left=prefix||'网球复盘',text=row?.note||'未能定位可靠击球，保留原片回放。',detail='';
 if(rep&&r){
   left=r.racket?.length?'技术回看   /   橙线为拍头路径':'技术回看';
   if(full){
    const [a,b]=game.compare;
    left=a===b?'球路透视   /   第 '+(j+1)+' 拍':'球路对比   /   第 '+(a+1)+'、'+(b+1)+' 拍'
   }
   sub=[game.source,game.low?'横移与球速均为单机位估算':'速度、落点与球路高度均为单机位估算'].filter(Boolean).join('   /   ');
   detail=row.insight||r.tip||'';
   if(!full&&game.result&&f>game.tail-F*1.1){left='全场赛果   /   '+game.event;sub=game.credit}
 }
 label(g,34,863,left,rep?22:25,rep?wood:paper,true,'left',544);
 label(g,35,902,sub,rep?18:17,rep?paper:muted,false,'left',550);
 label(g,650,detail?862:884,text,29,paper,true,'left',995);
 if(detail)label(g,651,905,detail,21,c,false,'left',990);
}
const darkTile=document.createElement('canvas');darkTile.width=20;darkTile.height=34;
function drawFilmSource(g,x,y,w,h,i,j,replay){
 localDraw(g,x,y,w,h,()=>{
  g.scale(w/1280,h/720);
  const r=DATA[j],side=r?.side??0,col=team[side],rect=geometry;
  if(rect[2]<900&&!replay){
    const dc=darkTile.getContext('2d');dc.drawImage(v,0,0,20,34);
    g.save();g.globalAlpha=.29;g.drawImage(darkTile,0,0,1280,720);g.restore()
  }
  g.drawImage(v,...rect);
  if(!r)return;
  const p=S.balls[i],hit=r.h;
  let start=Math.max(i-Math.round(F*.39),i>=hit?hit:0),pts=[];
  if(p){
    for(let t=start;t<=i;t++){
      let a=S.balls[t],q=pts.at(-1);
      if(!a||cuts.has(t)||q&&Math.hypot(q[0]-a[0],q[1]-a[1])>Math.max(48,4200/F))pts=[];
      if(a)pts.push(a)
    }
    if(pts.length>1){
     let n=Math.floor(pts.length/2);
     for(const [arr,th]of [[pts.slice(0,n+1),2],[pts.slice(n),4]]){
       stroke(g,arr,navy,th+3);stroke(g,arr,col,th,arr.some(t=>t[2])?[8,5]:null)
     }
    }
    if(p[2])g.setLineDash([6,4]);oval(g,p,10,10,navy,5);oval(g,p,10,10,col,2.3);g.setLineDash([])
  }
  if(r.end&&!r.net&&i>=r.b&&i-r.b<F*.32&&S.balls[r.b]){
    const q=S.balls[r.b],pt=[q[0],q[1]+4];oval(g,pt,19,7,navy,5);oval(g,pt,19,7,col,3)
  }
  if(replay){
    for(let k=0;k<2;k++){
     let q=S.poses[i]?.[k];if(!q)continue;
     for(let [a,b]of links)if(q[a]&&q[b]){let ps=[q[a],q[b]];stroke(g,ps,navy,4.6);stroke(g,ps,k?team[1]:b<8?paper:team[0],2)}
     for(let a of q)if(a){oval(g,a,4,4,navy);oval(g,a,2.6,2.6,team[k])}
    }
    const rac=r.racket?.filter(z=>z[0]<=i).map(z=>z.slice(1));
    if(rac?.length&&i<=r.h+Math.round(.18*F)){stroke(g,rac,navy,6);stroke(g,rac,wood,3.5);for(let p of rac)oval(g,p,3.5,3.5,wood)}
  }
 })
}
function filmShot(i,seg){
 if(seg&&Number.isInteger(seg.j))return seg.j;
 let lo=0,hi=DATA.length;
 while(lo<hi){const mid=(lo+hi)>>1;if(DATA[mid].h>i)hi=mid;else lo=mid+1}
 return Math.max(0,lo-1)
}
function displayFilm(i,seg){
 const g=filmPen,j=filmShot(i,seg),r=DATA[j],isCompare=seg.kind==='compare';
 if(r)active=r;frame=i;box(g,0,0,1680,944,navy);
 titleStrip(g,i,j,!r||i<r.h);filmInfo(g,i,j,seg.kind,isCompare);
 if(!isCompare)drawFilmSource(g,0,102,1280,720,i,j,seg.kind!=='match');
 else{
  const [a,b]=game.compare;
  label(g,42,143,'球路透视',33,paper,true);label(g,225,147,'半速回看    /    单机位估算',20,muted);
  label(g,1230,144,S.players[r.side]+'   ·   '+game.rows[j].stroke,28,team[r.side],true,'right',560);
  const progress=clip((i-seg.a)/Math.max(1,seg.b-seg.a),0,1),t=(seg.part+progress)/seg.count;
  stageGame(g,0,179,1280,536,i,j,a,t);
  for(let [n,k] of [...new Set([a,b])].entries()){
    if(k>j)continue;
    const x=54+425*n,c=team[DATA[k].side];rule(g,x,763,x+44,763,c,6);
    label(g,x+60,763,'第 '+pad(k+1)+' 拍   '+game.rows[k].stroke,23,c,true,'left',319)
  }
  label(g,1234,763,'虚线为地面投影',19,muted,false,'right');
  drawFilmSource(g,1298,236,364,205,i,j,true)
 }
 rule(g,0,822,1279*i/Math.max(1,game.tail),822,team[r?.side??0],3);
}
function showFinal(page=0){
 const g=filmPen,t=game,shots=DATA;
 box(g,0,0,1680,944,navy);box(g,46,43,9,76,team[0],4);
 label(g,78,68,t.headline,43,paper,true,'left',1050);
 label(g,80,110,[S.title,t.event,S.date].filter(Boolean).join('   /   '),20,muted,false,'left',1010);
 label(g,1626,64,pad(shots.length)+' 拍    /    '+dec((t.last-t.first)/F,2)+' 秒',32,paper,true,'right');
 label(g,1626,110,!shots.length?'原片时长':shots.at(-1).end&&!shots.at(-1).net?'从首拍触球算至末拍首跳':'首拍至末拍触球 · 视频时间',19,muted,false,'right');
 for(let w=0;w<2;w++){
   const c=team[w],x=48+w*808;
   box(g,x,159,776,229,panel,21);
   label(g,x+31,201,'AB'[w]+'   '+S.players[w],31,c,true,'left',570);label(g,x+744,201,w?'远端':'近端',20,muted,false,'right');
   rule(g,x+31,236,x+745,236);
   const top=shots.filter(q=>q.side===w&&num(q.speed)).sort((a,b)=>b.speed-a.speed)[0];
   const pts=[[t.low?'横移峰值':'跑速峰值',dec(t.peaks[w],1),'km/h'],[(t.low?'横移':'移动')+'距离'+(t.part[w]?' · 有效片段':''),dec(t.totals[w],1),'m'],['最快一拍'+(top?'   #'+pad(top.id):''),dec(top?.speed),'km/h']];
   for(let [k,item]of pts.entries()){
     const l=x+[32,284,525][k];label(g,l,272,item[0],21,muted,false,'left',225);label(g,l,330,item[1],46,k===2?c:paper,true,'left',123);label(g,l+132,340,item[2],20,muted)
   }
 }
 label(g,53,448,'逐拍球速',31,paper,true);label(g,234,451,'触球至首跳的水平平均速度   /   km/h',19,muted);
 if(shots.length>30)label(g,1005,450,(page+1)+' / '+Math.ceil(shots.length/30),20,muted);
 for(let side of [0,1]){let x=side?1445:1172;oval(g,[x+7,450],7,7,team[side]);label(g,x+25,449,S.players[side],22,team[side],true,'left',side?159:217)}
 const base=721,items=shots.slice(page*30,page*30+30),pitch=1568/Math.max(1,items.length),max=shots.reduce((z,s)=>Math.max(z,s.speed||0),1);
 rule(g,56,base,1624,base);
 for(let [i,r]of items.entries()){
  const x=56+(i+.5)*pitch,w=Math.min(78,.56*pitch),h=177*(r.speed||0)/max,c=team[r.side],y=base-h;
  if(h>0){box(g,x-w/2,y,w,h,c,7);box(g,x-w/2,base-7,w,7,c)}
  label(g,x,y-31,dec(r.speed),29,paper,true,'center',pitch-6);label(g,x,747,'#'+pad(r.id),20,c,true,'center',pitch-3);
  label(g,x,780,game.rows[r.id-1].stroke,20,muted,false,'center',pitch-4)
 }
 if(!shots.length)label(g,840,599,'没有可核实的击球片段',30,muted,false,'center');
 rule(g,50,825,1630,825);
 label(g,52,867,t.result?'全场赛果':'回合复盘',21,wood,true);
 label(g,52,900,t.credit||shots.length+' 拍中，有 '+shots.filter(q=>num(q.speed)).length+' 拍可估算球速。',22,paper,true,'left',630);
 label(g,1627,864,t.low?'低机位仅统计横移。球速按水平距离与飞行时间计算。':'跑速取 0.5 秒内的场上位移，球速按水平距离和飞行时间计算。',20,paper,false,'right');
 label(g,1627,899,t.summaryNote||'单机位估算，供复盘参考。球速与发球测速仪读数口径不同。',18,muted,false,'right')
}

function setPlaying(){
 const label=playing?'暂停':frame===active.b?'重播':'播放';
 $('play').innerHTML=(playing?icons.pause:icons.play)+label;
 $('series').querySelector('span').textContent=running?'结束连看':'连看 '+DATA.length+' 拍';
 $('series').setAttribute('aria-pressed',running);$('slowRacquet').setAttribute('aria-pressed',slow);
 $('slowRacquet').querySelector('span').textContent=slow?'停止':'慢放'
}
function paint(i,exact=false){
 if(!ready||!active||v.readyState<2)return;
 const r=active;frame=exact?clip(Math.round(i),0,S.frames-1):clip(Math.round(i),r.a,r.b);
 drawMain(r,frame);worldView(r,frame);
 const f=frame-r.h,d=clip(frame-r.a,0,r.b-r.a);
 $('progress').value=frame;$('progress').style.setProperty('--p',d/(r.b-r.a||1)*100+'%');
 $('tick').style.left=(r.h-r.a)/(r.b-r.a||1)*100+'%';
 $('state').textContent=S.empty?'原片':frame>r.b?'回位':frame===r.b?$('land').textContent:f===0?'触球':f<0?'来球':'飞行中';
 $('time').textContent='原片 '+(S.origin+frame/S.fps).toFixed(2)+' s';
 $('stamp').textContent=(d/S.fps).toFixed(2)+' / '+((r.b-r.a)/S.fps).toFixed(2)+' s';
 $('playmark').textContent=S.empty?'未定位击球':'AB'[r.side]+' · '+S.players[r.side];
 const cross=r.model&&Math.round(r.h+(r.b-r.h)*r.model.cross);
 for(let [a,t]of [['impact',r.h],['cross',cross],['land',r.b]])$(a).setAttribute('aria-pressed',String(t===frame));
 $('back').disabled=frame<=r.a;$('ahead').disabled=frame>=r.b;
 setPlaying()
}
function stop(all=true){
 clearTimeout(goTimer);goTimer=0;playing=false;slow=false;seeking=null;v.pause();if(all)running=false;
 if(active)setPlaying()
}
const toSource=i=>S.origin+(i+.08)/S.fps;
const toFrame=t=>Math.floor((t-S.origin)*S.fps+.0001);
function jump(i,play=false,slo=false){
 if(!ready||!active)return;
 clearTimeout(goTimer);playing=false;v.pause();
 const target=clip(Math.round(i),active.a,active.b);
 slow=slo;seeking={target,play,slo};
 const current=toFrame(v.currentTime);
 if(!v.seeking&&current===target&&v.readyState>=2){finishSeek();return}
 v.currentTime=clip(toSource(target),0,Math.max(.001,v.duration-.001))
}
function finishSeek(){
 if(byKind()){finishPieceSeek();return}
 if(!seeking||v.seeking||v.readyState<2)return;
 const {target,play,slo}=seeking;
 seeking=null;paint(target);$('loading').hidden=true;
 if(play)resume(slo)
}
function resume(slo=false){
 if(!ready||!active)return;
 playing=true;slow=slo;
 v.playbackRate=slo?.25:speed;
 setPlaying();v.play().catch(e=>{if(e.name!=='AbortError')stop()})
}
function toggle(){
 if(!ready||!active)return;
 if(playing||goTimer||seeking?.play){stop();return}
 if(frame>=active.b)jump(active.a,true);else resume()
}
function advance(t){
 if(byKind()){advanceFilm(t);return}
 if(!playing||seeking||v.seeking||!ready)return;
 const r=active,i=Math.round((t-S.origin)*S.fps);
 const last=slow?Math.min(r.b,r.h+Math.max(4,Math.round(.17*S.fps))):r.b;
 if(i>=last){
   playing=false;slow=false;v.pause();
   if(frame!==last)jump(last);else setPlaying();
   if(running&&r.id<DATA.length){goTimer=setTimeout(()=>{goTimer=0;choose(r.id+1,true)},580)}
   else{running=false;setPlaying()}
 }else if(i>=r.a&&i!==frame)paint(i)
}
function choose(id,series=false){
 const target=DATA[id-1];if(!target||!ready)return;
 stop();active=target;running=series;refresh();
 jump(series?target.a:target.h,series);
 if(!series)window.scrollTo({top:0,behavior:'instant'})
}
function seek(i){stop();jump(i)}
function setView(simple){
 mode=simple?'simple':'pro';
 document.body.classList.toggle('simple',simple);
 document.body.classList.toggle('professional',!simple);
 $('lightButton').setAttribute('aria-pressed',simple);$('fullButton').setAttribute('aria-pressed',!simple);
 (simple?$('cinema'):$('screen')).appendChild($('loading'));
 if(active&&!simple){refresh();if(ready&&!v.seeking)paint(frame,true)}
 window.scrollTo(0,0)
}
function loadClip(blob){
 v.src=URL.createObjectURL(blob);v.load()
}
function setup(){
 document.body.classList.toggle('portrait',geometry[2]<geometry[3]);
 document.documentElement.style.setProperty('--row-height',Math.min(430,Math.max(1,DATA.length)*34)+'px');
 if(!DATA.length){
  // The video may still be viewed even when there are no reliable shots.
  active={id:0,side:0,a:0,h:0,b:S.frames-1,k:2,col:orange,type:'原片回看',hit:0,rate:null,speed:null,run:[null,null],spin:'未判定',why:'没有可核实的击球片段。',obs:'未定位到可靠击球，点击画面可回看原片。',tip:'试试机位固定、场线和击球点清晰的片段。',racket:[],wrist:[],box:geometry,missing:'未定位击球'};
  S.empty=true;wide=true;document.body.classList.add('noShots');
  for(const key of ['impact','cross','slowRacquet','prev','next'])$(key).disabled=true;
  $('tick').hidden=true;$('zoomFrame').hidden=true;$('impact').textContent='触球';
  document.querySelector('.comment div+div b').textContent='建议';
 }
 $('reportTitle').textContent=[S.title,S.date].filter(Boolean).join(' · ');
 $('resultSummary').textContent=S.empty?'未定位到可靠击球，已保留两个视图。':S.players.join('  /  ')+' · 共 '+DATA.length+' 拍，其中 '+DATA.filter(r=>r.speed).length+' 拍有球速。';
 $('methodNote').textContent=S.method||'侧视球路以站位、估计的触球高度和首跳时间拟合重力参考弧线。透视视角为虚拟机位，缺少高度时只画场地投影。球速不等于雷达初速。';
 $('racketNote').textContent=headAvailable?'橙色实线标出有拍框依据的拍头路径。拍头速度为投影估计，仅适合同机位比较。橙色虚线只表示可见的持拍腕。':'画面中的橙色虚线跟随持拍腕。腕部相对速度按手腕相对肩部的画面位移和场地比例估算。缺少拍框依据时不报告拍头速度。';
 document.querySelector('.racketSwitch').lastChild.textContent=headAvailable?'拍头':'挥拍';
 document.querySelector('.boardtitle h2').firstChild.textContent=speedKind==='rate'?'挥拍速度':speedKind==='wristSpeed'?'持拍腕速度':'水平球速';
 document.querySelector('.racketSwitch').title=headAvailable?'拍头实线，证据不足时显示腕部虚线':'持拍腕参考，用橙色虚线表示';
 $('headTrack').disabled=!(headAvailable||wristAvailable);
 $('pose').disabled=!Object.keys(S.poses).length;
 $('trace').disabled=!Object.keys(S.balls).length;
 if(S.empty)$('series').hidden=true;
 document.querySelector('.heatCompare .unit').textContent=landings.length+' 个可用落点';
 document.querySelector('.notebook .unit').textContent=(S.empty?'0':DATA.length)+' 拍';
 for(const k of [0,1])document.querySelector('[data-filter="'+k+'"] span').textContent=landings.filter(r=>r.k===k).length;
 summaryCards();initHeat();initPlots();
 if(S.empty){
  $('rankRows').textContent='尚无可统计的击球';
  $('notes').textContent='没有可核实的击球片段，已保留原片回看。'
 }
 const lite=!['#pro','#perspective','#top'].includes(location.hash);
 setView(lite);setPlaying();
 for(const id of ['trace','pose','headTrack'])$(id).onchange=()=>paint(frame);
 $('sound').onchange=()=>{v.muted=!$('sound').checked||(byKind()&&currentPiece().kind!=='match')};
 $('fullButton').onclick=()=>useFilm(false);$('lightButton').onclick=()=>useFilm(true);
 $('framing').onclick=e=>{e.stopPropagation();wide=!wide;refresh();paint(frame)};
 $('view').onclick=$('play').onclick=toggle;
 $('back').onclick=()=>seek(frame-1);$('ahead').onclick=()=>seek(frame+1);
 $('impact').onclick=()=>seek(active.h);$('land').onclick=()=>seek(active.b);
 $('cross').onclick=()=>{if(active.model)seek(active.h+(active.b-active.h)*active.model.cross)};
 $('prev').onclick=()=>choose(active.id-1);$('next').onclick=()=>choose(active.id+1);
 $('series').onclick=()=>running?stop():choose(1,true);
 $('slowRacquet').onclick=()=>{if(slow){stop();return}stop();jump(active.h-Math.max(4,Math.round(.17*S.fps)),true,true)};
 $('progress').oninput=e=>seek(+e.target.value);
 for(const el of document.querySelectorAll('[data-rate]'))el.onclick=()=>{speed=+el.dataset.rate;v.playbackRate=speed;for(const u of document.querySelectorAll('[data-rate]'))u.setAttribute('aria-pressed',u===el)};
 document.onkeydown=e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||e.target.matches('input:not([type=range]),textarea,select,#movieLink')||!ready)return;
  if(byKind()){
   if(e.code==='Space'){e.preventDefault();if(!e.repeat)flipFilm()}
   return
  }
  const actions={Space:toggle,ArrowLeft:()=>$('back').click(),ArrowRight:()=>$('ahead').click(),ArrowUp:()=>$('prev').click(),ArrowDown:()=>$('next').click()};
  if(actions[e.code]){e.preventDefault();actions[e.code]()}
 };
 $('download').onclick=()=>{
   const a=document.createElement('a'),url=URL.createObjectURL(new Blob(['\uFEFF',S.csv],{type:'text/csv;charset=utf-8'}));
   a.href=url;a.download=(S.title||'网球复盘')+'_逐拍数据与建议.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),15000)
 };
 setupMovieDownload();
 if(location.protocol==='http:'||location.protocol==='https:'){
   let u=new URL(location.href);
   if(/\/review\/[0-9a-f]+$/.test(u.pathname)){
     $('uploadAnother').hidden=false;$('uploadAnother').onclick=()=>location.assign(new URL('../',u).href)
   }
 }
 v.muted=true;v.preload='auto';
 v.addEventListener('seeked',finishSeek);
 v.addEventListener('loadeddata',()=>{
  if(!v.videoWidth||!v.videoHeight){$('loading').textContent='未能解码画面，请使用兼容预览或 H.264 视频。';return}
  ready=true;
  if(byKind()){pieceStart(0);return}
  refresh();
  let start=active.h;
  if(!S.empty&&active.end&&active.speed&&S.balls[active.b])start=active.b;
  else if(!S.empty&&active.b>active.h){for(let i=active.b-1;i>=active.h;i--)if(S.balls[i]&&!S.balls[i][2]){start=i;break}}
  jump(start)
 });
 v.addEventListener('error',()=>{$('loading').hidden=false;$('loading').textContent='视频未能解码，请改用 H.264 MP4。'});
 let atTime=0;
 function callback(_,info){atTime=performance.now();advance(info.mediaTime);v.requestVideoFrameCallback(callback)}
 if(v.requestVideoFrameCallback)v.requestVideoFrameCallback(callback);
 setInterval(()=>{if((byKind()?filmOn:playing)&&performance.now()-atTime>75)advance(toFrame(v.currentTime)/S.fps+S.origin)},28);
 v.addEventListener('ended',()=>{if(byKind()&&v.ended)advanceFilm(v.duration,true);else if(playing)advance(v.duration+.05)});
 const parts=[];
 for(const tag of document.querySelectorAll('script.mediaPart')){
   let raw=tag.textContent.trim();
   if(Uint8Array.fromBase64)parts.push(Uint8Array.fromBase64(raw));
   else{let b=atob(raw),dst=new Uint8Array(b.length);for(let j=0;j<b.length;j++)dst[j]=b.charCodeAt(j);parts.push(dst)}
   tag.remove()
 }
 if(parts.length)loadClip(new Blob(parts,{type:S.mime}));
 else{
   const input=$('relink'),btn=document.createElement('button');
   btn.textContent='选择对应原片';btn.onclick=()=>input.click();
   $('loading').replaceChildren(btn);
   input.onchange=()=>{
     const f=input.files[0];if(!f)return;
     if(f.size!==S.sourceBytes){btn.textContent='文件大小不符，请重选原片';return}
     loadClip(f)
   }
 }
}
setup();


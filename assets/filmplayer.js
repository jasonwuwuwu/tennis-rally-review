// Animation timing always comes from the decoded source. During a still or a summary
// page a separate wall-clock pause keeps the same frame and respects click-to-pause.
const cutList=[{kind:'match',a:0,b:game.tail,rate:1}];
for(const [a,b,j]of game.clips){
 const h=DATA[j].h;
 if(h>a)cutList.push({kind:'slow',a,b:h-1,j,rate:.5});
 cutList.push({kind:'hold',a:h,b:h,j,ms:1233});
 if(b>h)cutList.push({kind:'slow',a:h+1,b,j,rate:.5})
}
if(game.compare){
 const [a,b]=game.compare,ids=[...new Set([a,b])];
 for(let [part,j]of ids.entries()){
  const r=DATA[j],next=DATA[j+1];
  let end=Math.min(game.tail,(next?.h??game.tail+1)-1,r.b+(game.isReference?Math.round(.24*F):0));
  if(j===a&&a!==b&&b===a+1&&DATA[b].h-r.b<=.65*F)end=DATA[b].h-1;
  cutList.push({kind:'compare',j,a:r.h,b:end,part,count:ids.length,rate:.5})
 }
}
const sheetCount=Math.max(1,Math.ceil(DATA.length/30));
for(let page=0;page<sheetCount;page++)cutList.push({kind:'summary',page,ms:page===sheetCount-1?0:6750});
let chapter=0,filmOn=false,waitingFilm=false,holdTimer=0,holdUntil=0,remaining=0,renderStamp=0,filmEpoch=0,storedFilm=null;
const currentPiece=()=>cutList[chapter];
function filmUpdate(){
 const last=chapter===cutList.length-1;
 const t=last?'重播':filmOn?'暂停':'播放';
 $('filmToggle').innerHTML=(filmOn?icons.pause:icons.play)+'<span>'+t+'</span>';
 $('filmToggle').setAttribute('aria-label',t);
 stage.setAttribute('aria-label',last?'赛后总结，点击重播':t+'网球复盘');
 stage.dataset.part=currentPiece().kind;stage.dataset.running=String(filmOn);
 $('filmBanner').hidden=filmOn||last||!ready;
}
function runHold(){
 clearTimeout(holdTimer);holdTimer=0;
 if(!filmOn||!byKind())return;
 holdUntil=performance.now()+remaining;
 holdTimer=setTimeout(()=>{holdTimer=0;if(byKind()&&filmOn)pieceStart(chapter+1)},remaining)
}
function filmPause(){
 ++filmEpoch;
 if(holdTimer){remaining=Math.max(1,holdUntil-performance.now());clearTimeout(holdTimer);holdTimer=0}
 filmOn=false;v.pause();filmUpdate()
}
function runFrame(){
 if(!filmOn||!ready||!byKind()||waitingFilm)return;
 const cur=currentPiece();
 if(cur.kind==='summary'||cur.kind==='hold'){runHold();return}
 v.playbackRate=cur.rate;v.muted=!$('sound').checked||cur.kind!=='match';
 const id=++filmEpoch;
 v.play().catch(err=>{
   if(id!==filmEpoch||!byKind()||err.name==='AbortError')return;
   if(!v.muted){v.muted=true;$('sound').checked=false;runFrame();return}
   filmPause()
 })
}
function finishPieceSeek(){
 if(!byKind()||!waitingFilm||v.seeking||v.readyState<2)return;
 const target=waitingFilm.target;waitingFilm=false;
 $('loading').hidden=true;
 displayFilm(target,currentPiece());renderStamp=performance.now();filmUpdate();
 runFrame()
}
function pieceStart(k,from=null,auto=true){
 clearTimeout(holdTimer);holdTimer=0;filmEpoch++;v.pause();
 chapter=clip(k,0,cutList.length-1);const cur=currentPiece();
 waitingFilm=false;filmOn=auto;remaining=cur.ms??0;
 if(cur.kind==='summary'){
   showFinal(cur.page);if(!remaining)filmOn=false;
   filmUpdate();if(filmOn)runHold();return
 }
 const target=clip(from??cur.a,cur.a,cur.b);
 waitingFilm={target};filmUpdate();
 if(!v.seeking&&toFrame(v.currentTime)===target&&v.readyState>=2){finishPieceSeek();return}
 v.currentTime=clip(toSource(target),0,Math.max(.001,v.duration-.001))
}
function advanceFilm(t,ended=false){
 if(!byKind()||!filmOn||waitingFilm||v.seeking||!ready)return;
 const cur=currentPiece();
 if(cur.kind==='hold'||cur.kind==='summary')return;
 const index=Math.round((t-S.origin)*F);
 if(index<cur.a-1&&!ended)return;
 if(ended||index>=cur.b){
   if(frame!==cur.b&&index>=cur.b-1)displayFilm(cur.b,cur);
   pieceStart(chapter+1);return
 }
 if(index<cur.a||index<=frame)return;
 displayFilm(index,cur);renderStamp=performance.now()
}
function flipFilm(){
 if(!ready||!byKind())return;
 if(chapter===cutList.length-1){pieceStart(0);return}
 if(filmOn){filmPause();return}
 filmOn=true;filmUpdate();runFrame()
}
function useFilm(open){
 if(open===byKind())return;
 if(open){
   const wasPlaying=playing;
   stop();setView(true);
   if(!ready)return;
   if(storedFilm&&frame===storedFilm.frame&&active.id===storedFilm.id){
     const memo=storedFilm;storedFilm=null;
     chapter=memo.chapter;remaining=memo.remaining;waitingFilm=false;
     filmOn=memo.running||wasPlaying;
     if(currentPiece().kind==='summary')showFinal(currentPiece().page);
     else displayFilm(frame,currentPiece());
     filmUpdate();if(filmOn)runFrame()
   }else{
     storedFilm=null;chapter=0;filmOn=wasPlaying;waitingFilm=false;
     if(v.seeking){pieceStart(0,frame,wasPlaying);return}
     displayFilm(Math.max(0,frame),currentPiece());filmUpdate();runFrame()
   }
 }else{
   const wasRunning=filmOn;
   filmPause();waitingFilm=false;
   storedFilm={chapter,frame,id:active.id,running:wasRunning,remaining};
   v.muted=!$('sound').checked;v.playbackRate=speed;
   setView(false)
 }
}
stage.onclick=flipFilm;
$('filmToggle').onclick=flipFilm;
stage.onkeydown=e=>{if(e.code==='Enter'){e.preventDefault();flipFilm()}};
$('maxFilm').onclick=async()=>{
 try{
  if(document.fullscreenElement)await document.exitFullscreen();
  else await $('cinema').requestFullscreen()
 }catch{ $('maxFilm').hidden=true }
};
if(!document.fullscreenEnabled)$('maxFilm').hidden=true;

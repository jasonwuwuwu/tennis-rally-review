// A hosted review streams exactly its job's MP4. A saved page decodes its own movie only on request.
function setupMovieDownload(){
 const link=$('movieLink'),label=link.querySelector('span'),badge=link.querySelector('b'),saved=$('savedMovie');
 const here=new URL(location.href),match=/\/review\/([0-9a-f]+)$/.exec(here.pathname);
 const notice=$('movieNotice');let timer;
 function tell(text){
  clearTimeout(timer);notice.textContent=text;notice.hidden=false;
  timer=setTimeout(()=>notice.hidden=true,5500)
 }
 function status(text,short,tip,waiting){
  link.hidden=false;label.textContent=text;badge.textContent=short;
  link.title=tip;link.setAttribute('aria-label',tip);
  link.setAttribute('aria-busy',waiting?'true':'false');
  link.classList.toggle('waiting',waiting);link.tabIndex=0
 }
 function done(url,name,size){
  link.download=name;link.href=url;
  status('下载精简版','MP4','下载精简版视频 MP4'+(size?' · '+(size/1048576).toFixed(1)+' MB':''),false);
  link.onclick=null
 }
 link.onkeydown=e=>{if(e.key===' '||(!link.hasAttribute('href')&&e.key==='Enter')){e.preventDefault();link.click()}};
 if(match&&/^https?:$/.test(here.protocol)){
  const api=route=>new URL('../'+route+'/'+match[1],here).href;
  let errors=0;
  function fail(message,retry){
   status(retry?'重新连接':'导出未完成',retry?'重试':'详情',message,false);
   link.onclick=e=>{e.preventDefault();tell(message);if(retry){errors=0;poll()}}
  }
  function pending(percent){
   const short=typeof percent==='number'?percent+'%':'…';
   status('生成 MP4',short,'正在生成精简版视频，可继续观看或换视频。',true);
   link.onclick=e=>{e.preventDefault();tell(link.title)}
  }
  async function poll(){
   if(link.hidden||!link.classList.contains('waiting'))pending();
   try{
    const res=await fetch(api('status'),{cache:'no-store'});
    if(!res.ok)throw Error('status');
    const job=await res.json();errors=0;
    if(job.movieState==='ready'){done(api('movie'),job.movieName);return}
    if(job.movieState==='failed'){fail(job.movieError||'未能生成精简版，请查看结果目录。',false);return}
    pending(job.moviePercent);
   }catch(e){
    if(++errors>3){fail('未能连接分析服务，可在结果文件夹中查看独立 MP4。',true);return}
   }
   setTimeout(poll,1200)
  }
  poll();return
 }
 if(!saved)return;
 const {file,name,size}=saved.dataset;
 if(file){
  done(new URL(encodeURIComponent(file),here).href,name,+size);
  link.title+=' · 请将视频和复盘页保存在同一文件夹';
  return
 }
 const chunks=document.querySelectorAll('script.filmPart');
 if(!chunks.length)return;
 link.download=name;
 status('下载精简版','MP4','下载精简版视频 MP4 · '+(+size/1048576).toFixed(1)+' MB',false);
 link.onclick=e=>{
  e.preventDefault();
  try{
   const parts=[];
   for(const node of chunks){
    const text=node.textContent.trim();
    if(Uint8Array.fromBase64)parts.push(Uint8Array.fromBase64(text));
    else{
     const raw=atob(text),bytes=new Uint8Array(raw.length);
     for(let i=0;i<bytes.length;i++)bytes[i]=raw.charCodeAt(i);
     parts.push(bytes)
    }
   }
   const blob=new Blob(parts,{type:'video/mp4'});
   if(blob.size!==+size)throw Error('damaged');
   const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;
   document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),60000)
  }catch(err){tell('未能读取内嵌视频，请使用结果目录中的独立 MP4。')}
 }
}


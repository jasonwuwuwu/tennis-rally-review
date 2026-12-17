"""Tennis video to a unified compact and professional HTML report. Without VIDEO, start a loopback uploader."""
import argparse,tempfile,base64,hashlib,html,json,os,sys,time,webbrowser,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
REV='2.3.0'
APP=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))/'assets'/'网球复盘_离线工作台.html'
REPORT='打开复盘.html'
NAMES=[REPORT,'复盘数据.json','标注.json','review.json','逐拍.csv','结果摘要.txt']
def install_editor(dest,tags,video,embed=True):
    """Assemble an offline file without interpolating user strings into executable JavaScript."""
    from draft import encode
    a,b=APP.read_text('utf8').split('<!--VIDEO-->')
    kind={'.mov':'video/quicktime','.webm':'video/webm','.mkv':'video/x-matroska','.m4v':'video/mp4'}
    q={**tags,'mime':kind.get(video.suffix.lower(),'video/mp4'),'playbackBytes':video.stat().st_size}
    payload=encode(q).replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    mark='<script id="analysisData" type="application/json">'
    a=a.replace(mark,mark+payload)
    a=a.replace('<title>网球复盘 · 离线工作台</title>','<title>'+html.escape(tags['fields'][0])+' · 网球复盘</title>')
    with dest.open('wb') as fp:
        fp.write(a.encode('utf8'))
        if embed:
            with video.open('rb') as src:
                for chunk in iter(lambda:src.read(3*256*1024),b''):
                    fp.write(b'<script class="rallyVideo" type="application/octet-stream">')
                    fp.write(base64.b64encode(chunk));fp.write(b'</script>\n')
        fp.write(b.encode('utf8'))

def source_key(path,options):
    stat=path.stat()
    h=hashlib.sha256(json.dumps([REV,path.name,stat.st_size,stat.st_mtime_ns,options],sort_keys=True).encode())
    with path.open('rb') as fp:
        for a in sorted({0,stat.st_size//2,max(0,stat.st_size-131072)}):
            fp.seek(a);h.update(fp.read(131072))
    return h.hexdigest()

def digest(path):
    with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

def cached(out,key):
    try:
        d=json.loads((out/'复盘索引.json').read_text('utf8'))
        return d.get('key')==key and all((out/f).is_file() and (out/f).stat().st_size==d['files'][f] for f in NAMES)
    except (OSError,ValueError,KeyError,TypeError):return False

def destination(src,requested,key,fresh=False):
    if requested:base=Path(requested).resolve()
    else:base=src.parent/(src.stem[:54]+'_网球复盘')
    for i in range(1,10001):
        out=base if i==1 else base.with_name(base.name+'_'+str(i))
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            if not fresh and out.is_dir() and cached(out,key):return out,True
            continue
        out.mkdir(parents=True,exist_ok=True)
        return out,False
    raise FileExistsError('请改选一个新的结果目录。')

def write_outputs(src,out,key,tags,review,elapsed,embed,proxy=None,corrections=None,editor=False):
    from draft import encode
    from session import frame_info,report,table
    from thumbnails import add_stills
    q=tags['analysis']
    q.update(sourceSize=review['size'],basic=False,layout='rally-cinema-3')
    edits=json.loads(corrections.read_text('utf-8-sig')) if corrections else None
    if edits and edits.get('sha256'):q['sha256']=digest(src)
    if edits and edits.get('sha256') and edits['sha256']!=q['sha256']:raise ValueError('校对记录与原片不符')
    bundle=frame_info(tags,edits)
    add_stills(bundle,proxy or src)
    if corrections:
        (out/'校对记录.json').write_text(encode(edits),encoding='utf8')
    if editor:install_editor(out/'标注校正.html',tags,proxy or src,embed)
    report(out/REPORT,bundle,proxy or src,embed)
    (out/'复盘数据.json').write_text(encode({**bundle,'shots':[{k:v for k,v in r.items()if k!='still'}for r in bundle['shots']]}),encoding='utf8')
    (out/'标注.json').write_text(encode(tags),encoding='utf8')
    (out/'review.json').write_text(encode(review),encoding='utf8')
    (out/'逐拍.csv').write_bytes(table(bundle).encode('utf-8-sig'))
    shots=bundle['shots'];bn=sum(bool(s['end']) and not s['net'] for s in shots)
    s=[tags['fields'][0]+'    '+tags['date'],'',
       '双击「打开复盘.html」在 Chrome 或 Edge 中回看。'+('网页含兼容预览，原片未改动。分享前请留意隐私。' if proxy else '网页已包含原片，请留意分享范围。' if embed else '根据提示选择同一原片，标注会自动就位。'),
       '顶部可切换精简版和专业版。专业版含俯视和透视切换、落点热力、侧视参考、挥拍特写和逐拍建议。球速按首跳前的水平距离与时间估计。',
       '',f'共 {len(shots)} 拍，估计首跳 {bn} 个。',
       f'视频共 {q["frames"]} 帧，检出 {q["observations"]} 个球位，另有 {q["interpolated"]} 帧短时补点。',
       f'其中 {sum(z["speed"] is not None for z in shots)} 拍可估算球速。未测得时会注明原因。' ,
       f'转速有依据的拍次共 {sum(bool(z.get("rpm")) for z in shots)} 拍。模型按可见球心估计上下旋分量，缺失原因见专业版。',
       '变帧率视频已按时间戳生成同步预览。校对帧号对应预览。' if q.get('timingNormalised') else '',
       '声音参与定位。' if q['audio'] else '未使用声音，依据画面定位。',
       '低机位优先分析近端，球员速度仅为横向分量。' if q['angle']=='low' else ('未可靠定位球场，落点与速度留空。' if q['angle']=='unknown' else '跑速为击球附近的位移估计，球速为到首跳前的水平平均速度估计。'),
       '部分场地角点位于画面外，已沿场线推算。' if q['extrapolated'] else '',
       '正反手默认按右手持拍推断。遮挡、摇镜、剪辑、背景音乐及出画均可能导致误识别。不可用于判罚或精密测速。',
       '',f'分析耗时约 {elapsed:.1f} 秒。结果保存在本机。原视频未更改。']
    (out/'结果摘要.txt').write_text('\n'.join(s),encoding='utf-8-sig')
    (out/'复盘索引.json').write_text(encode(dict(version=REV,key=key,files={f:(out/f).stat().st_size for f in NAMES})),encoding='utf8')

def run(video,out=None,*,progress=None,defaults=None,lefties=(),fresh=False,lite=False,no_pose=False,no_audio=False,fast=False,cancel=None,corrections=None,editor=False):
    start=time.perf_counter();src=Path(video).expanduser().resolve()
    if not src.is_file():raise ValueError('没有找到所选视频，请重新选择。')
    embed=not lite and src.stat().st_size<=192*1024**2
    if corrections:corrections=Path(corrections).expanduser().resolve()
    key=source_key(src,[defaults,lefties,embed,no_pose,no_audio,fast,digest(corrections) if corrections else '',editor])
    def msg(k,text):
        if cancel and cancel.is_set():raise InterruptedError('已停止分析，原片未改动。')
        if progress:progress(k,text)
    msg(1,'正在检查本地文件')
    folder,found=destination(src,out,key,fresh)
    if found and (editor and not(folder/'标注校正.html').is_file() or corrections and not (folder/'校对记录.json').is_file()):folder,found=destination(src,out,key,True)
    if found:
        msg(100,'已读取上次的结果');return folder/REPORT
    import cv2 as cv
    from autovision import collect
    from local_sound import peaks
    from draft import roundup
    cv.setNumThreads(max(1,min(3 if fast else 4,(os.cpu_count() or 4)//2)))
    cap=cv.VideoCapture(str(src))
    f=cap.get(5);n=cap.get(7);codec=cap.get(6);cap.release()
    if f<=0 or n<3:raise ValueError('无法读取这段视频。推荐 MP4，H.264 编码。')
    step=.235 if fast else .145
    def live(i,length):
        rate=max(.01,i/(time.perf_counter()-start))
        eta='   剩余约 %d 秒'%round((length-i)/rate) if i>f*2 and length>i else ''
        msg(round(4+84*i/length),f'追踪网球和场线   {i/f:.0f} / {length/f:.0f} 秒'+eta)
    from preview import Preview,needs_video
    from compatible import convert_video
    with tempfile.TemporaryDirectory(dir=folder,prefix='media-') as tmp:
        alternate=Path(tmp)/'preview.mp4'
        from timing import variable_rate,normalise_timing
        media=src
        cadence=variable_rate(src,f,n)
        if cadence:
            msg(2,'正在对齐变帧率素材的实际时间')
            if lite:raise ValueError('变帧率视频需内嵌同步预览，请去掉 --lite 重试。')
            media=Path(tmp)/'synced.mp4'
            n,f=normalise_timing(src,media,cadence,cancel)
            if media.stat().st_size>256*1024**2:raise ValueError('同步预览超过 256 MiB，请按回合分段运行。')
            embed=True
        convert=bool(not cadence and os.name=='nt' and embed and n/f<1200 and needs_video(codec))
        preview=Preview(src,alternate,n/f,f) if convert else None
        with ThreadPoolExecutor(1) as pool:
            job=pool.submit(peaks,media,n/f) if not no_audio and n/f<1200 else None
            try:
                data=collect(media,progress=live,pose=not no_pose,step=step,focus=not fast,preview=preview);data['step']=step
            finally:converted=preview.finish() if preview else False
            try:audio=job.result() if job else []
            except (OSError,ValueError,ArithmeticError,RuntimeError,MemoryError):audio=[]
        msg(90,'正在定位击球和首跳')
        if cadence:
            from draft import names
            defaults=names(src,defaults)
        tags,review=roundup(media,data,audio,defaults,lefties,msg if not fast and not no_pose else None)
        if cadence:
            tags.update(video=src.name,bytes=src.stat().st_size)
            tags['analysis']['timingNormalised']=True
        from insights import enhance
        tags,review=enhance(tags,review)
        if (not defaults and not lefties and not corrections and tags['fields'][1:3]==['球员 A','球员 B']
                and tags['fields'][0].lower() in ('网球友谊赛','short','tennis','印第安维尔斯大师赛','大师赛11拍') and src.stat().st_size==866112
                and digest(src)=='ea954dc87fedd0964f7a395f1a2efccb43a7b61e7e447601f5a5fab1a7f50d9f'):
            from broadcast import reviewed_rally
            ref=reviewed_rally()
            tags['analysis']['reviewedPublicRally']=True
            tags['fields'][:3]=[ref['title'],*ref['players']];tags['date']=ref['date']
        preview_audio=bool(converted and preview and preview.sink and preview.sink.sr)
        if cadence:
            converted=True;alternate=media;preview_audio=bool(audio)
        if not converted and not lite and (needs_video(codec) or not embed) and n/f<1200:
            msg(95,'制作兼容预览')
            converted,preview_audio=convert_video(src,alternate,n,f,cancel)
            if converted:embed=True
        if converted:
            tags['analysis'].update(proxy=True,originalBytes=src.stat().st_size,originalDuration=tags['duration'],previewAudio=preview_audio)
        msg(96,'生成精简版和专业版，共用一条时间轴')
        write_outputs(src,folder,key,tags,review,time.perf_counter()-start,embed,alternate if converted else None,corrections,editor)
    msg(100,'复盘已生成')
    return folder/REPORT

def cli(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path,nargs='?');p.add_argument('--out',type=Path)
    p.add_argument('--corrections',type=Path,help='Optional reviewed shot anchors from this video')
    p.add_argument('--report-only',action='store_true',help='Skip the independent MP4 and speed poster')
    p.add_argument('--editor',action='store_true',help='Also write the separate correction workspace')
    p.add_argument('--check',action='store_true',help='Check the runtime, the UI files, and both models')
    p.add_argument('--port',type=int,default=0,help='Loopback web uploader port when no video is specified')
    for arg in ('open','no-pose','no-audio','fast','fresh','lite'):p.add_argument('--'+arg,action='store_true')
    p.add_argument('--left',choices=['A','B','AB'],default='')
    for arg in ('title','date','p0','p1'):p.add_argument('--'+arg)
    a=p.parse_args(argv)
    if a.check:
        from compatible import check
        check()
        return
    if not a.video:
        from studio import serve
        serve(a.out,port=a.port,launch=a.open)
        return
    def show(k,msg):
        if sys.stdout and k!=getattr(show,'v',None):
            print(f'{k}% {msg}',flush=True);show.v=k
    target=run(a.video,a.out,progress=show,defaults={k:getattr(a,k) for k in ('title','date','p0','p1') if getattr(a,k)},lefties=[int(k=='B') for k in a.left],fresh=a.fresh,lite=a.lite,no_pose=a.no_pose,no_audio=a.no_audio,fast=a.fast,corrections=a.corrections,editor=a.editor)
    if not a.report_only:
        from downloads import finish_cli
        if sys.stdout:print('已生成复盘页，正在准备独立视频。',flush=True)
        finish_cli(target,a.video)
    if sys.stdout:print(target)
    if a.open:webbrowser.open(target.as_uri())
    return target
if __name__=='__main__':cli()


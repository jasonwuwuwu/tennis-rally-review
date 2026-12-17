"""Attach the finished MP4 to its own report without ever decoding or rewriting the source video."""
import base64, hashlib, html, json, os, re, sys, tempfile, time
from pathlib import Path

MARK=b'<!--FILM_DOWNLOAD-->'
MOVIE='精简版.mp4'
POSTER='逐拍球速.png'
LIMIT=96*1024**2
MAX_PAGE=240*1024**2

def download_name(title):
    clean=re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]','_',str(title or '')).strip('. ')[:48]
    return (clean or '网球复盘')+'_精简版.mp4'

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def attach_movie(page,film,name=None,embed=True):
    """Insert inert chunks, or a local sibling link for large files. The template is replaced atomically."""
    page,film=Path(page),Path(film)
    size=film.stat().st_size
    if not size:raise ValueError('精简版文件为空。')
    inline=embed and size<=LIMIT and page.stat().st_size+size*4//3<=MAX_PAGE
    if not inline and film.parent.resolve()!=page.parent.resolve():
        raise ValueError('大视频需与复盘页放在同一文件夹。')
    label=html.escape(name or film.name,quote=True)
    side='' if inline else html.escape(film.name,quote=True)
    header=f'<span id="savedMovie" hidden data-name="{label}" data-file="{side}" data-size="{size}"></span>\n'.encode()
    with tempfile.TemporaryDirectory(prefix='download-',dir=page.parent) as td:
        new=Path(td)/'report.html'
        count=0
        with page.open('rb') as src,new.open('xb') as fp:
            for line in src:
                if line.strip()!=MARK:fp.write(line);continue
                count+=1
                fp.write(header)
                if inline:
                    with film.open('rb') as media:
                        for block in iter(lambda:media.read(786432),b''):
                            fp.write(b'<script type="application/octet-stream" class="filmPart">'+base64.b64encode(block)+b'</script>\n')
        if count!=1:raise ValueError('复盘页版本不匹配，独立视频已保留在结果目录。')
        for attempt in range(30):
            try:new.replace(page);break
            except PermissionError:
                if attempt==29:raise
                time.sleep(.2)
    return inline

def ensure_movie(page,source=None,progress=None,filename=None):
    """One review directory owns one film. An interrupted or edited export is never passed off as another film."""
    from movie import export
    from rebuild import extract
    page=Path(page).resolve()
    folder=page.parent
    meta=folder/'复盘数据.json'
    data=json.loads(meta.read_text('utf-8-sig'))
    if not data.get('shots'):raise ValueError('未定位到击球，暂时无法生成标注视频。可先校对击球帧。')
    index=folder/'复盘索引.json'
    state=json.loads(index.read_text('utf8')) if index.exists() else {}
    film=folder/MOVIE
    poster=folder/POSTER
    sig=sha(meta)
    ready=state.get('movie',{})
    if film.exists() and ready.get('data')==sig and ready.get('sha256')==sha(film):
        if progress:progress(100)
        return film
    if film.exists() or poster.exists():raise ValueError('请保留已有文件，使用 --fresh 在新目录生成复盘。')
    if progress:progress(1)
    with tempfile.TemporaryDirectory(prefix='mp4-',dir=folder) as tmp:
        media=Path(source) if source else None
        if data.get('proxy') or not media or not media.is_file():
            media=Path(tmp)/'input.mp4'
            if not extract(page,media):raise ValueError('需要选择对应的原片才能导出视频。')
        out=Path(tmp)/MOVIE
        image=Path(tmp)/POSTER
        export(data,media,out,image,progress=progress)
        if film.exists() or poster.exists():raise FileExistsError('输出目录已有文件。')
        out.replace(film)
        if image.exists():image.replace(poster)
    title=filename or download_name(data.get('title'))
    inline=attach_movie(page,film,title)
    state.setdefault('files',{})[page.name]=page.stat().st_size
    state['movie']=dict(data=sig,sha256=sha(film),name=title,inline=inline)
    with tempfile.TemporaryDirectory(dir=folder)as tmp:
        p=Path(tmp)/'index'
        p.write_text(json.dumps(state,ensure_ascii=False,separators=(',',':')),'utf8')
        p.replace(index)
    if progress:progress(100)
    return film

def reason(exc):
    if isinstance(exc,ValueError):return str(exc)[:140]
    if 'RALLY_FONT' in str(exc):return '请安装中文字体或设置 RALLY_FONT 后重新导出。'
    if isinstance(exc,OSError) and exc.errno==28:return '磁盘空间不足，请释放空间后再试。'
    return '视频导出未完成，请检查磁盘空间、中文字体和 FFmpeg。'

def finish_cli(page,source):
    try:
        def update(n):
            if n//10!=getattr(update,'last',-1):
                print(f'精简版 MP4  {n}%',flush=True)
                update.last=n//10
        print(ensure_movie(page,source,update),flush=True)
    except Exception as exc:
        print('复盘页已保留。'+reason(exc),file=sys.stderr)
        print(type(exc).__name__,str(exc)[:200],file=sys.stderr)
        return False
    return True


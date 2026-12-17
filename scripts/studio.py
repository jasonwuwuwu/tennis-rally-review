"""Upload a local file in the user's browser, run the same CLI pipeline, open the same two-mode report."""
from pathlib import Path
import json, os, secrets, shutil, tempfile, threading, webbrowser, re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import unquote,urlsplit

TYPES={'.mp4','.m4v','.mov','.mkv','.webm','.avi'}
def create_server(out=None,port=0):
    from session import ASSETS
    from autodraft import run
    dest=Path(out or Path.cwd()/'TennisReviews').expanduser().resolve()
    dest.mkdir(exist_ok=True,parents=True)
    token=secrets.token_urlsafe(20);prefix='/'+token+'/'
    jobs={};busy=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def route(self):
            path=urlsplit(self.path).path
            if self.headers.get('Host')!=self.server.host or not path.startswith(prefix):return None
            return path[len(prefix):]
        def headers_for(self,code,mime,size):
            self.send_response(code)
            self.send_header('Content-Type',mime);self.send_header('Content-Length',str(size))
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.end_headers()
        def answer(self,code,info):
            b=json.dumps(info,ensure_ascii=False).encode()
            self.headers_for(code,'application/json; charset=utf-8',len(b));self.wfile.write(b)
        def page(self,path):
            with path.open('rb')as f:
                self.headers_for(200,'text/html; charset=utf-8',os.fstat(f.fileno()).st_size)
                try:shutil.copyfileobj(f,self.wfile,256*1024)
                except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):pass
        def do_GET(self):
            path=self.route()
            if path=='':return self.page(ASSETS/'upload.html')
            if path and '/'in path:
                route,jid=path.split('/',1)
                job=jobs.get(jid)
                if job and route=='status':return self.answer(200,{k:v for k,v in job.copy().items() if k!='path'})
                if job and route=='review' and job.get('path'):return self.page(job['path'])
            self.answer(404,{'error':'此页面已失效，请重新启动分析。'})
        def do_POST(self):
            if self.route()!='analyze' or self.headers.get('Origin')!='http://'+self.server.host or self.headers.get('X-Tennis-Upload')!='video':
                return self.answer(403,{'error':'请从本次启动的页面选择视频。'})
            try:size=int(self.headers.get('Content-Length','0'))
            except ValueError:size=0
            if size<=0 or size>shutil.disk_usage(dest).free-16*1024**2:
                return self.answer(400,{'error':'空文件或磁盘剩余空间不足。'})
            name=unquote(self.headers.get('X-Filename','')).replace('\\','/').split('/')[-1]
            name=re.sub(r'[\x00-\x1f<>:"|?*]','_',name).strip('. ')
            p=Path(name)
            if p.suffix.lower() not in TYPES:return self.answer(415,{'error':'请选 MP4、MOV、MKV、WebM 或 AVI 视频。'})
            try:params=json.loads(unquote(self.headers.get('X-Match','{}')))
            except ValueError:params={}
            if not isinstance(params,dict):params={}
            defaults={k:str(params[k]).strip()[:40] for k in ['p0','p1','title','date'] if params.get(k)}
            if not busy.acquire(blocking=False):return self.answer(409,{'error':'正在分析上一段，请稍候。'})
            tmp=None
            try:
                self.connection.settimeout(90)
                tmp=tempfile.TemporaryDirectory(prefix='rally-source-',dir=dest)
                raw=Path(tmp.name)/(p.stem[:95]+p.suffix)
                remain=size
                with raw.open('xb')as fp:
                    while remain:
                        data=self.rfile.read(min(remain,1024**2))
                        if not data:raise OSError('incomplete')
                        fp.write(data);remain-=len(data)
                jid=secrets.token_hex(10)
                job=jobs[jid]={'id':jid,'percent':1,'message':'已读取原片'}
                def work():
                    try:
                        def msg(k,text):job.update(percent=min(99,k),message=text)
                        target=run(raw,dest/(p.stem[:38]+'_网球复盘'),progress=msg,defaults=defaults)
                        job.update(path=target,percent=100,message='复盘已生成',done=True)
                    except Exception as exc:
                        job.update(error=str(exc) if isinstance(exc,ValueError) else '无法分析该视频，请试试固定帧率 H.264 MP4。')
                    finally:
                        try:tmp.cleanup()
                        finally:busy.release()
                threading.Thread(target=work,daemon=False).start()
            except Exception:
                if tmp:tmp.cleanup()
                busy.release()
                return self.answer(400,{'error':'读取视频失败，请检查文件和磁盘空间。'})
            self.answer(202,{'id':jid})
    app=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    app.host=f'127.0.0.1:{app.server_port}'
    app.url='http://'+app.host+prefix
    return app
def serve(out=None,port=0,launch=False):
    with create_server(out,port)as app:
        print(app.url,flush=True)
        if launch:webbrowser.open(app.url)
        try:app.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':serve(launch=True)


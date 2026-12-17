"""Make a browser-compatible MP4 while scanning HEVC on Windows. No external encoder."""
from pathlib import Path
import ctypes as c,uuid,os
from fractions import Fraction
import numpy as np
import cv2 as cv

ptr,ui,i64=c.c_void_p,c.c_uint32,c.c_int64
def check(hr):
    if hr<0:raise OSError('Windows media: 0x%08X'%(hr&0xffffffff))

def guid(name):return c.cast(c.create_string_buffer(uuid.UUID(name).bytes_le),ptr)

def call(obj,index,*args):
    entry=c.cast(obj,c.POINTER(c.POINTER(ptr)))[0][index]
    check(c.WINFUNCTYPE(c.c_long,ptr,*[type(x) for x in args])(entry)(obj,*args))

def release(obj):
    if obj and obj.value:
        call(obj,2);obj.value=None

def format_id(prefix):return guid(prefix+'-0000-0010-8000-00aa00389b71')

def field(obj,key,val):
    if isinstance(val,str):call(obj,24,guid(key),format_id(val))
    elif isinstance(val,tuple):call(obj,22,guid(key),c.c_uint64((val[0]<<32)+val[1]))
    else:call(obj,21,guid(key),ui(val))

MAJOR='48eba18e-f8c9-4687-bf11-0a74c9f96a8f'
SUBTYPE='f7e34c9a-42e8-4714-b74b-cb29d72c35e5'

class WindowsPreview:
    def __init__(self,out,w,h,fps,audio):
        self.out=Path(out);self.fps=fps;self.w=w-w%2;self.h=h-h%2
        self.n=0;self.sr=0;self.source=audio;self.end_audio=0
        self.video=ui();self.audio=ui();self.writer=ptr();self.options=ptr()
        self.mf=c.WinDLL('mfplat.dll');self.io=c.WinDLL('mfreadwrite.dll');self.ole=c.OleDLL('ole32.dll')
        self.thread=False;self.shutdown=False
        try:
            try:self.ole.CoInitializeEx(None,0);self.thread=True
            except OSError:pass
            check(self.mf.MFStartup(0x20070,0));self.shutdown=True
            check(self.mf.MFCreateAttributes(c.byref(self.options),ui(2)))
            field(self.options,'08b845d8-2b74-4afe-9d53-be16d2d5ae4f',1)
            field(self.options,'a634a91c-822b-41b9-a494-4de4643612b0',1)
            check(self.io.MFCreateSinkWriterFromURL(c.c_wchar_p(str(self.out.resolve())),None,self.options,c.byref(self.writer)))
            self.vtype(True);self.vtype(False)
            if audio and len(audio[0])>0:
                x,rate,origin=audio
                if rate not in (44100,48000):
                    rate2=44100;tt=np.arange(0,len(x)-1,rate/rate2);jj=tt.astype(int)
                    x=x[jj]+(tt-jj)*(x[jj+1]-x[jj]);rate=rate2
                self.sr=rate
                self.pcm=np.rint(x.clip(-1,1)*32767).astype('<i2')
                self.offset=round(origin*rate) if abs(origin)<3 else 0
                self.atype(True);self.atype(False)
            call(self.writer,5)
        except Exception:
            self.close(False);raise
    def vtype(self,output):
        obj=ptr()
        check(self.mf.MFCreateMediaType(c.byref(obj)))
        try:
            field(obj,MAJOR,'73646976')
            field(obj,SUBTYPE,'34363248' if output else '56555949')
            field(obj,'e2724bb8-e676-4806-b4b2-a8d6efb44ccd',2)
            field(obj,'1652c33d-d6b2-4012-b834-72030849a37d',(self.w,self.h))
            f=Fraction(float(self.fps)).limit_denominator(1001)
            field(obj,'c459a2e8-3d2c-4e44-b132-fee5156c7bb0',(f.numerator,f.denominator))
            field(obj,'c6376a1e-8d0a-4027-be45-6d9a0ad39bb6',(1,1))
            if output:
                field(obj,'20332624-fb0d-4d9e-bd0d-cbf6786c102e',max(1200000,min(7200000,round(self.w*self.h*4.9))))
                call(self.writer,3,obj,c.pointer(self.video))
            else:call(self.writer,4,self.video,obj,ptr())
        finally:release(obj)
    def atype(self,output):
        obj=ptr()
        check(self.mf.MFCreateMediaType(c.byref(obj)))
        try:
            field(obj,MAJOR,'73647561');field(obj,SUBTYPE,'00001610' if output else '00000001')
            field(obj,'37e48bf5-645e-4c5b-89de-ada9e29b696a',1)
            field(obj,'5faeeae7-0290-4c31-9e8a-c534f68d9dba',self.sr)
            field(obj,'f2deb57f-40fa-4764-aa33-ed4f2d1ff669',16)
            field(obj,'1aab75c8-cfef-451c-ab95-ac034b8e1731',12000 if output else 2*self.sr)
            if output:call(self.writer,3,obj,c.pointer(self.audio))
            else:
                field(obj,'322de230-9eeb-43bd-ab7a-ff412251541d',2)
                call(self.writer,4,self.audio,obj,ptr())
        finally:release(obj)
    def sample(self,stream,raw,start,end):
        buf=ptr();sm=ptr();size=ui(raw.nbytes)
        check(self.mf.MFCreateMemoryBuffer(size,c.byref(buf)))
        try:
            dest=ptr();call(buf,3,c.pointer(dest),ptr(),ptr())
            try:c.memmove(dest,raw.ctypes.data,raw.nbytes)
            finally:call(buf,4)
            call(buf,6,size)
            check(self.mf.MFCreateSample(c.byref(sm)))
            call(sm,42,buf)
            call(sm,36,i64(start));call(sm,38,i64(end-start))
            call(self.writer,6,stream,sm)
        finally:release(sm);release(buf)
    def push(self,im):
        n=self.n;a=round(n*1e7/self.fps);b=round((n+1)*1e7/self.fps)
        tile=cv.cvtColor(im[:self.h,:self.w],cv.COLOR_BGR2YUV_I420)
        self.sample(self.video,tile,a,b)
        if self.sr:
            x=self.end_audio;y=round((n+1)*self.sr/self.fps)
            q=np.zeros(max(0,y-x),'<i2')
            j=max(0,x-self.offset);k=min(len(self.pcm),y-self.offset)
            if k>j:
                start=max(0,self.offset-x)
                q[start:start+k-j]=self.pcm[j:k]
            if len(q):self.sample(self.audio,q,round(x*1e7/self.sr),round(y*1e7/self.sr))
            self.end_audio=y
        self.n+=1
    def close(self,finish=True):
        try:
            if finish and self.writer:call(self.writer,11)
        finally:
            release(self.writer);release(self.options)
            if self.shutdown:self.mf.MFShutdown();self.shutdown=False
            if self.thread:self.ole.CoUninitialize();self.thread=False

def needs_video(code):
    label=int(code).to_bytes(4,'little',signed=False).decode('ascii','ignore').lower()
    return label not in ('h264','avc1','x264','vp80','vp90','av01')

class Preview:
    """Encode on a single media thread with bounded back pressure and no intermediate frames on disk."""
    def __init__(self,source,dst,duration,fps):
        from concurrent.futures import ThreadPoolExecutor
        from collections import deque
        self.source=source;self.dst=Path(dst);self.duration=duration;self.fps=fps
        self.pool=ThreadPoolExecutor(1);self.tasks=deque();self.sink=None;self.failed=False
    def start(self,im):
        if self.failed:return
        try:
            if self.sink is None:
                from local_sound import win_pcm
                try:audio=win_pcm(self.source,self.duration) if self.duration<1200 else None
                except (OSError,ValueError,AttributeError):audio=None
                self.sink=WindowsPreview(self.dst,im.shape[1],im.shape[0],self.fps,audio)
            self.sink.push(im)
        except (cv.error,ValueError,TypeError,RuntimeError,AttributeError,ArithmeticError,OSError):self.failed=True
    def offer(self,im):
        if not self.failed:
            if len(self.tasks)>=4:self.tasks.popleft().result()
            self.tasks.append(self.pool.submit(self.start,im))
    def finish(self):
        try:
            while self.tasks:self.tasks.popleft().result()
            if self.sink:
                try:self.pool.submit(self.sink.close,not self.failed).result()
                except (ValueError,RuntimeError,OSError):self.failed=True
        finally:self.pool.shutdown()
        if self.failed or not self.sink or not self.dst.exists():return False
        test=cv.VideoCapture(str(self.dst))
        ok=test.isOpened() and abs(test.get(7)-self.sink.n)<=1 and test.read()[0]
        test.release()
        return bool(ok)


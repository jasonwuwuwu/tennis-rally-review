"""Transient detection. Windows uses Media Foundation, other platforms can use imageio-ffmpeg."""
from pathlib import Path
import sys,subprocess,os
import numpy as np

def win_pcm(path,seconds=None):
    """Decode through the local Windows Media Foundation runtime, requesting PCM."""
    import ctypes as c,uuid
    p,u,l=c.c_void_p,c.c_uint32,c.c_long
    def guid(s):
        return c.create_string_buffer(uuid.UUID(s).bytes_le)
    def call(o,idx,*args):
        func=c.cast(o,c.POINTER(c.POINTER(p)))[0][idx]
        hr=c.WINFUNCTYPE(l,p,*[type(i) for i in args])(func)(o,*args)
        if hr<0:raise OSError('Media Foundation %d: %08x'%(idx,hr&0xffffffff))
    def release(o):
        if o:call(o,2)
    def check(hr):
        if hr<0:raise OSError('Media Foundation: %08x'%(hr&0xffffffff))
    major=guid('48eba18e-f8c9-4687-bf11-0a74c9f96a8f')
    subtype=guid('f7e34c9a-42e8-4714-b74b-cb29d72c35e5')
    audio=guid('73647561-0000-0010-8000-00aa00389b71')
    pcm=guid('00000001-0000-0010-8000-00aa00389b71')
    nch=guid('37e48bf5-645e-4c5b-89de-ada9e29b696a')
    rate=guid('5faeeae7-0290-4c31-9e8a-c534f68d9dba')
    bps=guid('f2deb57f-40fa-4764-aa33-ed4f2d1ff669')
    mf=c.WinDLL('mfplat.dll');read=c.WinDLL('mfreadwrite.dll');ole=c.OleDLL('ole32.dll')
    thread=False
    try:ole.CoInitializeEx(None,0);thread=True
    except OSError:pass
    check(mf.MFStartup(0x20070,1))
    src=p();kind=p();chosen=p()
    stream=u(0xfffffffd);data=bytearray();origin=None
    try:
        check(read.MFCreateSourceReaderFromURL(c.c_wchar_p(str(Path(path).resolve())),None,c.byref(src)))
        call(src,4,u(0xfffffffe),u(0));call(src,4,stream,u(1))
        check(mf.MFCreateMediaType(c.byref(kind)))
        ptr=lambda x:c.cast(x,p)
        call(kind,24,ptr(major),ptr(audio));call(kind,24,ptr(subtype),ptr(pcm))
        call(src,7,stream,p(),kind)
        call(src,6,stream,c.pointer(chosen))
        def num(g):
            result=u();call(chosen,7,ptr(g),c.pointer(result));return result.value
        channels,fr,bits=num(nch),num(rate),num(bps)
        if bits!=16 or not 1<=channels<=16 or not 4000<=fr<=192000:raise OSError('Unsupported PCM format')
        while True:
            sm=p();flags=u();t=c.c_int64()
            call(src,9,stream,u(0),p(),c.pointer(flags),c.pointer(t),c.pointer(sm))
            try:
                if flags.value&3:break
                if not sm:continue
                if origin is None:origin=t.value/1e7
                if seconds is not None and t.value/1e7-origin>seconds:break
                buf=p();call(sm,41,c.pointer(buf))
                try:
                    dest=p();size=u()
                    call(buf,3,c.pointer(dest),p(),c.pointer(size))
                    try:data.extend(c.string_at(dest,size.value))
                    finally:call(buf,4)
                finally:release(buf)
            finally:release(sm)
    finally:
        release(chosen);release(kind);release(src)
        mf.MFShutdown()
        if thread:ole.CoUninitialize()
    samples=np.frombuffer(data,'<i2').reshape(-1,channels).mean(axis=1,dtype='float32')/32768
    return samples,fr,float(origin or 0)

def decode(path,seconds):
    if os.name=='nt':
        try:return win_pcm(path,seconds)
        except (OSError,ValueError,AttributeError):pass
    if getattr(sys,'frozen',False):return None
    try:
        import imageio_ffmpeg
        cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-i',str(path),'-vn','-t',str(seconds),'-ar','16000','-ac','1','-f','f32le','-']
        p=subprocess.run(cmd,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if not p.returncode:return np.frombuffer(p.stdout,dtype='<f4'),16000,0.
    except (ImportError,OSError,RuntimeError):pass
    return None

def intro_repeat(x,sr):
    """Identify a repeated intro by waveform correlation, never by cadence."""
    if len(x)<8*sr or len(x)>sr*900:return 0
    s=max(1,round(sr/3500));a=x[::s];k=round(2.4*sr/s);z=a[:k]
    power=float(z@z)
    if power<.001:return 0
    m=1<<(len(a)+k-1).bit_length()
    cc=np.fft.irfft(np.fft.rfft(a,m)*np.conj(np.fft.rfft(z,m)),m)[:len(a)-k+1]
    acc=np.r_[0,np.cumsum(a*a,dtype='float64')]
    cc/=np.sqrt(np.maximum(1e-8,power*(acc[k:]-acc[:-k])))
    cc[:round(3.2*sr/s)]=0
    j=int(cc.argmax());n=k*s
    if cc[j]<.46:return 0
    delta=max(range(j*s-s,min(j*s+s+1,len(x)-n+1)),key=lambda i:float(x[:n]@x[i:i+n]))
    return delta/sr if np.corrcoef(x[:n],x[delta:delta+n])[0,1]>.86 else 0

def peaks(path,seconds):
    data=decode(path,seconds)
    if data is None:return []
    x,sr,offset=data
    if len(x)<sr*.45 or np.max(abs(x))<.0001:return []
    target=16000
    if sr!=target:
        j=np.arange(0,len(x)-1,sr/target);k=j.astype('int32')
        x=(x[k]+(j-k)*(x[k+1]-x[k])).astype('float32')
    n=len(x)//160;x=x[:n*160].reshape(-1,160)
    # 30 ms Hann window every 10 ms, for low frequency thumps and impact transients.
    m=np.lib.stride_tricks.sliding_window_view(np.pad(x.ravel(),(160,160)),480)[::160]
    env=[];bass=[]
    for start in range(0,n,5000):
        z=abs(np.fft.rfft(m[start:start+5000]*np.hanning(480).astype('float32'),axis=1))**2
        env.extend((np.sqrt(z[:,5:21].sum(1))+np.sqrt(z[:,21:151].sum(1)))/210)
        bass.extend(np.sqrt(z[:,2:6].sum(1))/210)
    env=np.asarray(env);bass=np.asarray(bass)
    strong=np.percentile(env,99);low=np.percentile(bass,99.8)
    fl=max(.0002,np.median(env)*1.7,strong*.24)
    used=np.zeros(n,'bool');res=[]
    for j in np.argsort(-env):
        if env[j]<fl:break
        if used[j]:continue
        before=np.median(env[max(0,j-18):max(1,j-2)])
        after=np.median(env[j:min(j+16,n)])
        if env[j]<max(.0001,before*1.4,after*1.17):continue
        used[max(0,j-48):j+49]=True
        res.append([round(j*.01+offset,4),round(float(env[j]/max(strong,1e-6)),3),round(float(bass[j]/max(low,1e-6)),3)])
    echo=intro_repeat(x.ravel(),target)
    if echo:res=[r for r in res if r[0]>2.4 or not any(abs(q[0]-r[0]-echo)<.045 for q in res)]
    return sorted(res)
if __name__=='__main__':
    import json
    for k,path in enumerate(sys.argv[1:]):
        audio=peaks(path,160)
        print(path[-20:],len(audio),[round(t,2) for t,v,b in audio if v>1 or v>.6 and b>1][:42])
        print(audio[:3])
        Path('audio%d.json'%k).write_text(json.dumps(audio))


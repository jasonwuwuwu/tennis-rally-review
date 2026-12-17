"""Offline candidate extraction for constant frame rate tennis videos."""
import argparse, json, subprocess
from pathlib import Path
import cv2 as cv
import numpy as np

def detect(f):
    # Color contrast is useful on hard courts. Keep distracting players out with size/shape gates.
    b,g,r=cv.split(f)
    mask=((cv.subtract(g,b)>31)&(cv.subtract(r,b)>14)&(g>123)&(r>99)&(cv.subtract(r,g)<32)).astype('uint8')
    n,lab,stat,cent=cv.connectedComponentsWithStats(mask)
    opts=[]
    for k in np.where((stat[:,4]>=3)&(stat[:,4]<165)&(stat[:,2]<20)&(stat[:,3]<23))[0]:
        x,y,w,h,a=[int(t) for t in stat[k]]
        cx,cy=cent[k]
        if x<4 or y<4 or y>f.shape[0]-5:continue
        tile=f[y:y+h,x:x+w][lab[y:y+h,x:x+w]==k].astype(int)
        s=tile[:,1]-tile[:,0]+.45*(tile[:,2]-tile[:,0])
        score=(float(np.mean(s))*.45+float(np.max(s))*.55)*min(1,a/9)
        opts.append([round(cx,1),round(cy,1),round(score),a])
    return sorted(opts,key=lambda z:-z[2])[:36]

def scan(src,begin,end,out,audio_only=False):
    if Path(src).resolve()==Path(out).resolve():raise ValueError('Choose a separate output path')
    v=cv.VideoCapture(str(src))
    if not v.isOpened():raise ValueError('Cannot read video')
    fps=v.get(cv.CAP_PROP_FPS)
    n=int(v.get(7));start=int(round(begin*fps)); stop=min(n,int(round(end*fps))) if end else n
    if fps<=0 or start<0 or stop<=start:raise ValueError('Invalid source or time range')
    if not audio_only:v.set(1,start)
    w,h=int(v.get(3)),int(v.get(4))
    size=min(w,1280),round(h*min(1,1280/w))
    result=dict(fps=fps,source_size=[w,h],size=size,first=start,last=stop-1,frames=[],sound=[])
    for j in range(start,start if audio_only else stop):
        ok,f=v.read()
        if not ok: break
        result['frames'].append(detect(cv.resize(f,size,interpolation=cv.INTER_AREA) if w!=size[0] else f))
    v.release()
    if not result['frames'] and not audio_only:raise ValueError('No decoded frames')
    if not audio_only:result['last']=start+len(result['frames'])-1
    try:
        import imageio_ffmpeg
        a=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-ss',str(start/fps),'-t',str((result['last']-start+1)/fps),'-i',str(src),'-vn','-ac','1','-ar','16000','-f','f32le','-'],capture_output=True,check=True)
        x=np.frombuffer(a.stdout,dtype='<f4')
        e=np.sqrt((x[:len(x)//160*160].reshape(-1,160)**2).mean(axis=1))
        if len(e)<3:raise ValueError('No usable audio')
        high=max(.0005,float(np.percentile(e,98.8))*.57,float(np.median(e))*1.65)
        picks=[]; used=np.zeros(len(e),bool)
        for i in np.argsort(-e):
            if e[i]<high:break
            if used[i]:continue
            picks.append(int(i));used[max(0,i-42):i+43]=True
        result['sound']=[[int(start+round(fps*i/100)),round(float(e[i]),5)] for i in sorted(picks) if start+round(fps*i/100)<=result['last']]
    except (ImportError,subprocess.CalledProcessError,ValueError,IndexError):pass
    Path(out).write_text(json.dumps(result,separators=(',',':')),encoding='utf8')
    print(len(result['frames']),'frames, audio',result['sound'][:45])
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('video');ap.add_argument('json')
    ap.add_argument('--start',type=float,default=0);ap.add_argument('--end',type=float,default=0)
    ap.add_argument('--audio-only',action='store_true',help='Skip frame processing for a fast first pass')
    o=ap.parse_args();scan(o.video,o.start,o.end,o.json,o.audio_only)

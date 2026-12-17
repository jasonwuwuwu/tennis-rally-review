"""CPU-only frame collection for tennis. Court, person boxes and poses need no prompts."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time,math
from functools import lru_cache
import cv2 as cv
import numpy as np
from models import model_path,read_model
from autocourt import detect,CORNERS,project

def court_guess(frame):
    try:
        r=detect(frame)
        if r is not None:
            h,s=r
            return [round(float(s),3),np.round(project(h,CORNERS).astype(float),1).tolist()]
    except (cv.error,ArithmeticError,ValueError,np.linalg.LinAlgError):
        pass
    return None

def make_plane(record):
    if not record:return None
    return cv.getPerspectiveTransform(CORNERS,np.float32(record[1]))

class People:
    def __init__(self,use_pose=True,fast=False):
        self.fast=fast
        self.net=read_model(model_path('people'))
        self.pose=read_model(model_path('pose')) if use_pose else None
        self.prev={}
        self.grids={}
        self.h=None
    def boxes(self,im,size):
        h,w=im.shape[:2];sf=size/max(w,h)
        sq=np.full((size,size,3),114,'uint8')
        sq[:round(h*sf),:round(w*sf)]=cv.resize(im,(round(w*sf),round(h*sf)))
        self.net.setInput(cv.dnn.blobFromImage(sq))
        r=self.net.forward()[0]
        conf=r[:,4]*r[:,5]
        if size not in self.grids:
            self.grids[size]=np.vstack([np.stack(np.meshgrid(np.arange(size//s),np.arange(size//s),s),-1).reshape(-1,3) for s in [8,16,32]])
        take=conf>.087
        if not take.any():return []
        grid=self.grids[size][take];r=r[take];conf=conf[take]
        q=(r[:,:2]+grid[:,:2])*grid[:,2:]/sf
        wh=np.exp(r[:,2:4])*grid[:,2:]/sf
        boxes=np.c_[q-wh*.5,wh]
        idx=cv.dnn.NMSBoxes(boxes.tolist(),conf.tolist(),.085,.45)
        return [[round(float(conf[i]),3),*np.rint(boxes[i]).astype(int).tolist()] for i in idx if wh[i,1]>max(20,h*.028)]
    @staticmethod
    def crop(im,box):
        _,x,y,w,h=box;X=x+w*.5;Y=y+h*.5
        m=192/max(35,w*1.22,h*.995)
        tile=cv.warpAffine(im,np.float32([[m,0,96-X*m],[0,m,128-Y*m]]),(192,256))
        return tile,m,X,Y
    def joints(self,im,box):
        return self.read_crop(im.shape[:2],*self.crop(im,box))
    def read_crop(self,extent,tile,m,X,Y):
        tile=(tile.astype('float32')-np.float32([103.53,116.28,123.675]))/np.float32([57.375,57.12,58.395])
        self.pose.setInput(cv.dnn.blobFromImage(tile,swapRB=True))
        xx,yy=self.pose.forward(self.pose.getUnconnectedOutLayersNames())
        fx=np.rint((xx[0].argmax(1)/2-96)/m+X).astype(int)
        fy=np.rint((yy[0].argmax(1)/2-128)/m+Y).astype(int)
        cf=np.minimum(xx[0].max(1),yy[0].max(1))
        pts=[[int(fx[k]),int(fy[k])] if cf[k]>.465 and 0<=fx[k]<extent[1] and 0<=fy[k]<extent[0] else None for k in range(5,17)]
        return pts if sum(bool(p) for p in pts)>=5 else []
    def __call__(self,im,court,reset=False):
        if reset:self.prev={};self.h=None
        if court and court[0]>.49:self.h=make_plane(court)
        h,w=im.shape[:2]
        boxes=self.boxes(im,480 if self.fast else 640)
        res=[None,None]
        if self.h is not None:
            far,mid,near=project(self.h,[[.5,0],[.5,.5],[.5,1]])
            s0=project(self.h,[[0,0],[1,0]])
            fw=np.linalg.norm(s0[1]-s0[0])
            fy,my,ny=far[1],mid[1],near[1];cx=far[0]
        else:
            fy,my,ny,cx,fw=.32*h,.5*h,.9*h,.5*w,.36*w
        for side in [0,1]:
            ranked=[]
            for box in boxes:
                c,x,y,b,r=box
                px=x+.5*b;py=y+r
                if px<0 or px>=w or py<0 or py>=h*1.17 or r>b*8 or b>r*2.2:continue
                if side==0:
                    if py<my+max((ny-my)*.04,8) or r<max((h*.055),fw*.20):continue
                    align=abs(py-ny)/max(30,ny-my)
                    scale=min(1,r/(.22*h))
                else:
                    if py>my+5 or py<fy-.32*fw or r>.55*fw or r<.066*fw or abs(px-cx)>1.05*fw:continue
                    align=abs(py-fy)/max(25,my-fy)
                    scale=min(1,r/(.145*fw))
                merit=c+.38*scale-.22*align-.2*abs(px-cx)/fw
                if side in self.prev:
                    xx,yy,t=self.prev[side]
                    dist=math.hypot(px-xx,py-yy)/max(t,r,20)
                    merit+=.37*max(0,1-.73*dist)
                if merit>.19:ranked.append((merit,box,px,py,r))
            if ranked:
                _,box,px,py,r=max(ranked)
                self.prev[side]=(px,py,r)
                pts=self.joints(im,box) if self.pose else []
                res[side]=[box,pts]
            else:self.prev.pop(side,None)
        return res

def motion_planes(im):
    b,g,r=cv.split(im)
    # Yellow-green chroma relative to blue, rejects moving white stripes and most clothes.
    return (g,cv.min(cv.subtract(g,b),cv.add(cv.subtract(r,b),25)))

@lru_cache(maxsize=4)
def grid(w,h):
    xx,yy=np.meshgrid(np.linspace(w*.06,w*.94,15),np.linspace(h*.065,h*.89,10))
    return np.float32(np.c_[xx.ravel(),yy.ravel()]).reshape(-1,1,2)

def compensation(src,target):
    # Track background features at half resolution. Keep moving players and the ball out of the fit.
    # A cached sparse grid needs no full-screen corner response on each frame.
    if src.shape[0]>src.shape[1]:
        pts=cv.goodFeaturesToTrack(src,96,.015,13,blockSize=4)
        if pts is None or len(pts)<10:return None
    else:pts=grid(src.shape[1],src.shape[0])
    v,ok,err=cv.calcOpticalFlowPyrLK(src,target,pts,None,winSize=(13,13),maxLevel=2,criteria=(3,10,.03))
    active=(ok[:,0]==1)&(err[:,0]<15)
    if active.sum()<10:return None
    delta=(v[active]-pts[active])[:,0]
    dx,dy=np.median(delta,axis=0)
    if abs(dx)+abs(dy)<.22:return None
    dev=np.linalg.norm(delta-[dx,dy],axis=1)
    if np.mean(dev<1.35)<.4:return None
    M,inliers=cv.estimateAffinePartial2D(pts[active],v[active],ransacReprojThreshold=1.2)
    if M is None or np.sum(inliers)<.45*active.sum() or abs(1-M[0,0])>.12:return None
    M[:,2]*=2
    return M

def candidates(left,now,right,pan=False):
    g,yellow=now
    if pan:
        raw=cv.max(cv.subtract(g,cv.addWeighted(left[0],.5,right[0],.5,0)),cv.subtract(yellow,cv.addWeighted(left[1],.5,right[1],.5,0)))
        u=cv.resize(g,None,fx=.5,fy=.5,interpolation=cv.INTER_AREA)
        def reg(other):
            M=compensation(cv.resize(other[0],None,fx=.5,fy=.5,interpolation=cv.INTER_AREA),u)
            if M is None:return other
            return tuple(cv.warpAffine(q,M,(g.shape[1],g.shape[0]),borderMode=cv.BORDER_REPLICATE) for q in other)
        left=reg(left);right=reg(right)
    dg=cv.subtract(g,cv.addWeighted(left[0],.5,right[0],.5,0))
    dy=cv.subtract(yellow,cv.addWeighted(left[1],.5,right[1],.5,0))
    mx=cv.max(dg,dy)
    if pan:mx=cv.min(mx,cv.add(raw,6))
    diff=cv.GaussianBlur(mx,(3,3),.72)
    valid=cv.bitwise_and(cv.compare(diff,17,cv.CMP_GT),cv.compare(g,92,cv.CMP_GT))
    n,lab,st,ct=cv.connectedComponentsWithStats(valid,connectivity=8)
    region=np.where((st[:,4]>=3)&(st[:,4]<325)&(st[:,2]<=31)&(st[:,3]<=35)&(st[:,1]>g.shape[0]*.065)&(st[:,1]<g.shape[0]*.975))[0]
    if region.size==0:return []
    xs,ys=np.rint(ct[region]).astype(int).T
    strength=diff[ys,xs].astype(float)
    sat=yellow[ys,xs].astype(float)
    sizes=st[region,4]
    # A coarse local crowding penalty downweights people, text, rackets and panning stands.
    near=cv.resize(valid,(max(1,g.shape[1]//8),max(1,g.shape[0]//8)),interpolation=cv.INTER_AREA)
    crowded=cv.blur(near,(5,5))[np.minimum(near.shape[0]-1,ys//8),np.minimum(near.shape[1]-1,xs//8)]
    score=.74*strength+1.25*sat+.15*g[ys,xs]+np.minimum(sizes,14)-crowded*1.28
    keep=np.where(((strength>=15)|(sat>22))&((score>=32)|(sat>16)))[0]
    ids=keep[np.argsort(-score[keep])[:24]]
    if not len(ids):return []
    return np.c_[ct[region[ids]].round(1),score[ids].round(),sat[ids],sizes[ids]].tolist()

class FocusCache:
    """In-memory player crops, independently bounded even on long clips."""
    def __init__(self,length,fps,people):
        self.scale=max(1,math.ceil(length/4200));self.fps=fps
        self.frames=deque(maxlen=min(72,2+round(.65*fps)))
        self.earlier=None;self.tiles={};self.used=0;self.net=people
    def feed(self,t,im):
        if t%self.scale==0 and self.used<96*1024**2:self.frames.append((t,im))
    def finish(self,t,ps,cuts):
        a,past=self.earlier or (t,ps)
        while self.frames and self.frames[0][0]<=t:
            j,im=self.frames.popleft()
            if self.used>=96*1024**2:break
            if any(a<cut<=t and j<cut for cut in cuts):continue
            alpha=(j-a)/max(1,t-a)
            for side in (0,1):
                a1=past[side];b1=ps[side]
                if not a1 and not b1:continue
                box=[(1-alpha)*x+alpha*y for x,y in zip((a1 or b1)[0],(b1 or a1)[0])]
                c,x,y,w,h=box
                chip,m,u,v=People.crop(im,(c,x,y-.05*h,w,1.05*h))
                ok,raw=cv.imencode('.jpg',chip,[cv.IMWRITE_JPEG_QUALITY,94])
                if not ok:continue
                self.tiles[j,side]=(raw,m,u,v);self.used+=raw.nbytes
        self.earlier=t,ps
    def joints(self,t,side,extent):
        if (t,side) not in self.tiles:return []
        raw,m,x,y=self.tiles[t,side]
        chip=cv.imdecode(raw,cv.IMREAD_COLOR)
        if chip is None:return []
        return self.net.read_crop(extent,chip,m,x,y)

def collect(path,progress=None,seconds=None,pose=True,step=.145,focus=False,preview=None):
    start=time.perf_counter()
    cap=cv.VideoCapture(str(path))
    if not cap.isOpened():raise ValueError('无法解码这个视频。请换用本地 MP4 视频。')
    fps=cap.get(cv.CAP_PROP_FPS)
    if not math.isfinite(fps) or not 1<=fps<=250:raise ValueError('原片帧率不可用。')
    length=int(cap.get(7))
    if seconds is not None:length=min(length,int(seconds*fps+.5)) if length>0 else int(seconds*fps+.5)
    if length<3:raise ValueError('未读到有效时长，建议先导出一段 MP4。')
    frames=[];cuts=[0];courts={};persons={};queue=deque(maxlen=5)
    fast=step>=.22
    yolo=People(pose,fast)
    cache=FocusCache(length,fps,yolo) if focus and pose else None
    small=None;last_y=last_c=-10000
    mark=None;stable=0;prev_court=None;pan=0
    def append_path():
        frames.append(candidates(queue[0],queue[2],queue[4],pan>0))
    running=deque()
    def read_result():
        i,j=running.popleft()
        persons[i]=j.result()
        if cache:cache.finish(i,persons[i],cuts)
    def read():
        ok,frame=cap.read()
        if not ok:return None
        H,W=frame.shape[:2]
        fac=min(1,(960 if fast else 1280)/max(W,H))
        if fac<1:frame=cv.resize(frame,(round(W*fac),round(H*fac)))
        planes=motion_planes(frame)
        thumb=cv.resize(planes[0],(100,56),interpolation=cv.INTER_AREA)
        return frame,planes,thumb,W,H
    try:
        with ThreadPoolExecutor(1) as pool, ThreadPoolExecutor(1) as reader:
            buffered=deque(reader.submit(read) for _ in range(min(length,4)))
            for t in range(length):
                decoded=buffered.popleft().result()
                if decoded is None:break
                if t+4<length:buffered.append(reader.submit(read))
                im,q,thumb,w0,h0=decoded
                h,w=im.shape[:2]
                if cache:cache.feed(t,im)
                if preview:preview.offer(im)
                if small is not None and cv.mean(cv.absdiff(small,thumb))[0]>28:
                    cuts.append(t);last_y=last_c=-10000
                    stable=0;mark=None;prev_court=None
                if small is not None and cv.mean(cv.absdiff(small[:22],thumb[:22]))[0]>.69:
                    # A stable upper background can flicker because of compression or lighting.
                    # Periodically test motion rather than re-registering every flickering frame.
                    if h>w:pan=round(.24*fps)
                    elif pan>0 or t%4==0:
                        delta=cv.absdiff(small[:22],thumb[:22])
                        if cv.countNonZero(cv.compare(delta,3,cv.CMP_GT))>48:pan=round(.22*fps)
                        else:pan=max(0,pan-1)
                else:pan=max(0,pan-1)
                small=thumb
                if not queue:queue.extend([q,q])
                queue.append(q)
                if len(queue)==5:append_path()
                court=None
                if t-last_c>=round(fps*.69):
                    last_c=t
                    static=mark is not None and cv.mean(cv.absdiff(thumb[:22],mark[:22]))[0]<2.5
                    if static and prev_court and prev_court[0]>.76 and stable<5:
                        court=prev_court;stable+=1
                    else:
                        court=court_guess(im);mark=thumb;stable=0
                        if court:prev_court=court
                        else:prev_court=None
                    if court:courts[t]=court
                if t-last_y>=max(1,round(fps*step)) or (court and t-last_y>.10*fps):
                    if len(running)>=3:read_result()
                    running.append((t,pool.submit(yolo,im,court,t==cuts[-1])));last_y=t
                if t%max(1,round(fps*.5))==0 and progress:progress(t,length)
            if queue:
                for _ in range(2):
                    queue.append(queue[-1])
                    if len(queue)==5:append_path()
            while running:read_result()
    finally:cap.release()
    if len(frames)<3:raise ValueError('没有足够的可读视频帧。')
    if progress:progress(len(frames),length)
    if cache and persons:cache.finish(len(frames)-1,persons[max(persons)],cuts)
    return dict(focus_cache=cache,fps=fps,size=[w,h],origin=[w0,h0],frames=frames,cuts=cuts,courts=courts,persons=persons,elapsed=round(time.perf_counter()-start,2))


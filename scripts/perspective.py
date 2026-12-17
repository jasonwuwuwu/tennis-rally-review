"""Perspective reprojection of world-space ball tracks on a metric court."""
import math
from functools import lru_cache
import numpy as np
import cv2 as cv

def color(h):
    return tuple(bytes.fromhex(h.strip('#'))[::-1])
GREEN=color('d4fa70');CYAN=color('6edbfa');INK=color('061826')
WHITE=color('f4fdff');C=[GREEN,CYAN]
def mix(a,b,x):return tuple(round(u*(1-x)+v*x) for u,v in zip(a,b))

class Court:
    """Camera on the right sideline, looking toward the net. World space in metres."""
    def __init__(self,width,height,yaw=59,tilt=24,dist=39):
        self.ss=3 if width<500 else 1
        self.w=width*self.ss;self.h=height*self.ss
        self.unit=self.w/1200
        a=math.radians(yaw);e=math.radians(tilt)
        eye=np.array([math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)])*dist
        center=np.array([0.,-.5,.4])
        forward=-eye/dist
        right=np.cross(forward,[0,0,1]);right/=np.linalg.norm(right)
        self.axes=np.array([right,np.cross(forward,right),forward])
        self.pos=eye+center
        self.focal=dist
        self.shift=np.zeros(2)
        test=np.array([[x,y,0] for y in (-17.45,17.45) for x in (-7.45,7.45)]+[[x,y,3.5] for y in (-16.2,15.5) for x in (-5.6,5.6)])
        coords=self.raw(test)
        extent=coords.max(0)-coords.min(0)
        factor=min(self.w*.96/extent[0],self.h*.93/extent[1])
        self.focal*=factor
        self.shift=[self.w*.50,self.h*.475]-factor*(coords.min(0)+coords.max(0))/2
        self.base=self.drawcourt()
    def raw(self,xyz):
        v=(np.asarray(xyz)-self.pos)@self.axes.T
        return v[...,:2]*self.focal/np.maximum(.1,v[...,2:])
    def project(self,xyz):
        return np.int32(np.rint(self.raw(xyz)+self.shift))
    def size(self,u):return max(1,round(u*self.unit))
    def drawcourt(self):
        w,h=self.w,self.h
        a=np.zeros((h,w,3),np.uint8)
        a[:]=np.linspace(color('0a1b29'),color('102d3a'),h,dtype='uint8')[:,None]
        def seg(track,c,px):
            cv.polylines(a,[self.project(track)],False,color(c),self.size(px),cv.LINE_AA)
        def poly(x0,y0,x1,y1,z,c):
            p=self.project([[x0,y0,z],[x1,y0,z],[x1,y1,z],[x0,y1,z]])
            cv.fillConvexPoly(a,p,color(c),cv.LINE_AA)
        def rect(x,y,col,width):
            seg([[-x,-y,0],[-x,y,0],[x,y,0],[x,-y,0],[-x,-y,0]],col,width)
        for i in np.arange(-18,19,3):seg([[i,-26,-.4],[i,26,-.4]],'153340',1)
        for i in np.arange(-18,19,3):seg([[-18,i,-.4],[18,i,-.4]],'153340',1)
        poly(-7.25,-17.25,7.25,17.25,-.31,'061824')
        poly(-7.25,-17.25,7.25,17.25,-.12,'153b43')
        poly(-7.25,-17.25,7.25,17.25,0,'1b525a')
        rect(7.25,17.25,'2f6970',1.7)
        poly(-5.485,-11.885,5.485,11.885,0,'153d56')
        poly(-4.115,-11.885,4.115,11.885,0,'1c5069')
        poly(-4.115,-6.4,4.115,6.4,0,'205977')
        rect(5.485,11.885,'bedbe1',3)
        for x in [-4.115,4.115]:seg([[x,-11.885,0],[x,11.885,0]],'a1cbd7',2.5)
        for y in [-6.4,6.4]:seg([[-4.115,y,0],[4.115,y,0]],'b2d4dd',2.4)
        seg([[0,-6.4,0],[0,6.4,0]],'b2d4dd',2.6)
        for y in [-1,1]:seg([[0,11.885*y,0],[0,11.62*y,0]],'deeff3',3)
        # Net with a dipped centre, visible posts, and a white tape.
        xx=np.linspace(-6.35,6.35,43)
        top=np.column_stack([xx,np.zeros_like(xx),.914+.156*(xx/6.35)**2])
        low=top.copy();low[:,2]=0
        back=a.copy()
        cv.fillPoly(a,[self.project(np.vstack((top,low[::-1])))],color('061724'),cv.LINE_AA)
        cv.addWeighted(a,.73,back,.27,0,dst=a)
        for i in range(len(top)):seg([low[i],top[i]],'274553',1)
        for q in [.25,.5,.75]:seg(top*q+low*(1-q),'2b4955',1)
        for i in [0,42]:
            seg([low[i],top[i]],'03131c',10)
            seg([low[i],top[i]],'75919e',3)
        seg(top,'eaf7fa',3.4);seg([low[21],top[21]],'b7d3dd',2)
        return a
    def display(self,samples,marks,current=None,players=None):
        im=self.base.copy()
        def circle(u,r,c,stroke=-1):
            cv.circle(im,tuple(u),self.size(r),c,self.size(stroke) if stroke>0 else -1,cv.LINE_AA)
        def ellipse(xy,rx,ry,c,lw=-1):
            cv.ellipse(im,tuple(xy),(self.size(rx),self.size(ry)),0,0,360,c,self.size(lw) if lw>0 else -1,cv.LINE_AA)
        def line(arr,c,px):
            if len(arr)>1:cv.polylines(im,[np.int32(arr)],False,c,self.size(px),cv.LINE_AA)
        if players:
            for w,q in enumerate(players):
                if q is None:continue
                foot=self.project(q)
                ellipse(foot,19,9,INK)
                ellipse(foot,17,7,C[w],4)
        # Soft floor trace and dashed height guide. Only reveal confirmed points up to this frame.
        for pts,side,faint in samples:
            if not len(pts):continue
            uv=self.project(pts)
            tint=C[side]
            if faint:
                line(uv,INK,8)
                line(uv,mix(tint,INK,.20),4.5)
                continue
            floor=pts.copy();floor[:,2]=0
            proj=self.project(floor)
            line(proj,color('0f3443'),5)
            if len(proj)>1:
                for k in range(0,len(proj),4):line(proj[k:k+3],mix(tint,INK,.34),2.6)
            for k in np.arange(.18,.98,.105):
                i=int(k*(len(uv)-1))
                if np.linalg.norm(uv[i]-proj[i])<self.size(27):continue
                line([uv[i],proj[i]],mix(tint,INK,.75),1)
            line(uv,INK,12);line(uv,tint,7)
            circle(uv[0],8,INK);circle(uv[0],5.3,tint)
        for pt,side in marks:
            pos=self.project(pt)
            ellipse(pos,23,11,INK,8)
            ellipse(pos,23,11,C[side],4)
            ellipse(pos,11,5,C[side])
        if current is not None:
            pos=self.project(current);fpos=self.project([*current[:2],0])
            if np.linalg.norm(pos-fpos)>self.size(16):
                ellipse(fpos,13,6,color('061822'))
                ellipse(fpos,11,5,color('c9f4ee'),2.5)
                for k in np.arange(0.,1.,.23):
                    line([(1-k)*pos+k*fpos,(.88-k)*pos+(k+.12)*fpos],WHITE,2)
            circle(pos,16,INK)
            circle(pos,13,WHITE)
            circle(pos,10,color('f7fc70'))
            circle(pos-self.size(3),3,WHITE)
        return cv.resize(im,(self.w//self.ss,self.h//self.ss),interpolation=cv.INTER_AREA) if self.ss>1 else im

class Flights:
    def __init__(self,d,pace):
        self.d=d;self.sh=d['shots'];self.p=pace
        self.xyz={int(r[0]):np.array(r[1:],float) for r in d.get('ball_xyz',[])}
        if any(v.shape!=(3,) or not np.all(np.isfinite(v)) or not (0<=v[2]<40) for v in self.xyz.values()):
            raise ValueError('Invalid ball_xyz samples')
        self.small=Court(364,178)
    def args(self,t,j,hold=False,compare=None):
        samples=[];marks=[]
        keys=[j] if compare is None else [i for i in compare if i<=j] if isinstance(compare,list) else range(compare,j+1)
        for k in keys:
            s=self.sh[k];side=s['side'];start=s['frame']
            end=min(t,self.sh[k+1]['frame'] if k<len(self.sh)-1 else self.d['last'])
            if t<start:continue
            chunks=[];segment=[]
            for f in range(start,end+1):
                if f in self.xyz:segment.append(self.xyz[f])
                elif segment:chunks.append(np.asarray(segment));segment=[]
            if segment:chunks.append(np.asarray(segment))
            samples.extend((ps,side,k!=j) for ps in chunks)
            if s.get('bounce') and s['bounce'][0]<=t:
                q=s['bounce'];marks.append(([(q[1]-.5)*8.23,(.5-q[2])*23.77,0],side))
        # When frozen at contact, the incoming trace ends at the racket.
        if hold and j>0 and compare is None:
            last=self.sh[j-1]
            head=last.get('bounce',[last['frame']])[0]
            tr=np.array([self.xyz[z] for z in range(head,t+1) if z in self.xyz])
            if len(tr)>1:samples.insert(0,(tr,last['side'],True))
        players=[]
        for track in self.p.tracks:
            q=track[t-self.p.first]
            players.append([(q[0]-.5)*8.23,(.5-q[1])*23.77,0] if np.isfinite(q).all() else None)
        return samples,marks,self.xyz.get(t),players
    def thumbnail(self,t,j,hold=False):
        return self.small.display(*self.args(t,j,hold))


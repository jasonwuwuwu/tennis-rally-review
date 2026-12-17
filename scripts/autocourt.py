"""Fit a tennis template to line segments. All intermediate coordinates are video pixels."""
import cv2 as cv
import numpy as np
import math

CORNERS=np.float32([[0,0],[1,0],[1,1],[0,1]])
OFF=(10.97/8.23-1)/2
S=5.485/23.77
CENTERS=np.float32([[0.,0.],[1,0],[1,1],[0,1],[.5,.5]])
LAYOUT=np.float32([[[-OFF,0],[1+OFF,0]],[[-OFF,1],[1+OFF,1]],[[0,0],[0,1]],[[1,0],[1,1]],[[0,S],[1,S]],[[0,1-S],[1,1-S]],[[.5,S],[.5,1-S]],[[-OFF,0],[-OFF,1]],[[1+OFF,0],[1+OFF,1]]])
def project(h,pts):
    ar=np.asarray(pts,dtype=np.float32)
    return cv.perspectiveTransform(ar.reshape(1,-1,2),h).reshape(ar.shape)

def make_score(im):
    g=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    k=max(7,round(im.shape[1]*.009)//2*2+1)
    bgr_min=np.min(im,axis=2)
    ridge=cv.subtract(g,cv.erode(g,cv.getStructuringElement(cv.MORPH_ELLIPSE,(k,k))))
    lines=np.minimum(np.clip((bgr_min.astype('float32')-93)/87,0,1),np.clip((ridge.astype('float32')-6)/33,0,1))
    return np.maximum(cv.dilate(lines,np.ones((3,3),'uint8')),cv.dilate(lines,np.ones((7,7),'uint8'))*.72)

def templatescore(planes,field,sub=32):
    h,w=field.shape
    v=np.linspace(.04,.96,sub,dtype='float32')
    xy=LAYOUT[:,0,None,:]*(1-v[None,:,None])+LAYOUT[:,1,None,:]*v[None,:,None]
    uv=np.c_[xy.reshape(-1,2),np.ones(len(xy)*sub,dtype='float32')]
    px=planes@uv.T
    x=np.rint(px[:,0]/np.where(abs(px[:,2])<1e-5,1,px[:,2])).astype('int32')
    y=np.rint(px[:,1]/np.where(abs(px[:,2])<1e-5,1,px[:,2])).astype('int32')
    sel=(x>=0)&(x<w)&(y>=0)&(y<h)
    v0=np.zeros(x.shape,'float32');v0[sel]=field[y[sel],x[sel]]
    counts=sel.reshape(-1,9,sub).sum(2)
    scores=v0.reshape(-1,9,sub).sum(2)/np.maximum(counts,sub*.32)
    weight=np.array([1.1,1.4,1.3,1.3,1.0,1.5,.8,.78,.78])
    return scores@weight/weight.sum(),scores

def detect(im,debug=False):
    h,w=im.shape[:2];gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    segments=cv.createLineSegmentDetector(cv.LSD_REFINE_STD).detect(gray)[0]
    if segments is None:return None
    field=make_score(im)
    horizontal=[];left=[];right=[]
    for x,y,u,v in segments.reshape(-1,4):
        if max(y,v)<h*.13:continue
        dx=u-x;dy=v-y;length=np.hypot(dx,dy)
        if length<max(w*.044,28):continue
        ix=np.clip(np.linspace(x,u,18).astype(int),0,w-1);iy=np.clip(np.linspace(y,v,18).astype(int),0,h-1)
        support=field[iy,ix].mean()
        if support<.125:continue
        weight=float(length*(.26+support))
        if abs(dy)<.12*abs(dx) and length>w*.068:
            mid=y+dy/dx*(w*.5-x);row=(weight,mid,dy/dx)
            if h*.145<mid<h*1.05:horizontal.append(row)
        if abs(dx)<.075*abs(dy) or abs(dx)>5*abs(dy) or max(y,v)<h*.34:continue
        mid=x+dx/dy*(h*.65-y)
        if dx/dy<0 and min(x,u)<.67*w and mid<w*.58:left.append((weight,mid,dx/dy))
        if dx/dy>0 and max(x,u)>.33*w and mid>w*.42:right.append((weight,mid,dx/dy))
    def nms(rows,d,sl,limit):
        chosen=[]
        for wt,m,s in sorted(rows,reverse=True):
            if not any(abs(m-r[0])<d and abs(s-r[1])<sl*max(1,abs(s)) for r in chosen):chosen.append((float(m),float(s)))
            if len(chosen)>=limit:break
        return chosen
    H=nms(horizontal,max(5,h*.007),.025,15)
    L=nms(left,w*.009,.049,6);R=nms(right,w*.009,.049,6)
    if debug:print('H/L/R',np.round(H,2).tolist(),np.round(L,2).tolist(),np.round(R,2).tolist())
    def cross(line,Y):
        m,s=line;q,k=Y
        x=(m+s*(q-h*.65-k*w*.5))/(1-s*k)
        return x,q+k*(x-w*.5)
    raw=[]
    for U in H:
        if U[0]>h*.7:continue
        for V in H:
            if V[0]<h*.48 or V[0]-U[0]<h*.135 or abs(U[1]-V[1])>.10:continue
            for ll in L:
                for rr in R:
                    A,B,D,E=cross(ll,U),cross(rr,U),cross(rr,V),cross(ll,V)
                    r=B[0]-A[0];n=D[0]-E[0]
                    if not (.11*w<r<1.6*w and .3*w<n<3.7*w and 1.12<n/r<6.6):continue
                    if not (.08*w<(A[0]+B[0])/2<.93*w and -.4*w<(D[0]+E[0])/2<1.4*w):continue
                    if not (.18<abs(ll[1]/rr[1])<5.):continue
                    xy=np.float32([A,B,D,E])
                    for offset in (0,OFF):
                        src=np.float32([[-offset,0],[1+offset,0],[1+offset,1],[-offset,1]])
                        raw.append(cv.getPerspectiveTransform(src,xy))
    if not raw:return None
    pts=np.array(raw)
    scores,parts=templatescore(pts,field)
    pick=int(np.argmax(scores))
    if debug:print('best',round(scores[pick],3),parts[pick].round(2),len(raw),project(pts[pick],CORNERS).round(1))
    if scores[pick]<.38 or (parts[pick]>.36).sum()<4 or max(parts[pick,4:6])<.26:return None
    best=pts[pick]
    # Refit all visible line centres instead of relying on the edge of a single stripe.
    for window in [6,4,3]:
        ip=[];wp=[]
        for a,b in LAYOUT:
            uv=a+(b-a)*np.linspace(.025,.975,75)[:,None]
            xy=project(best,uv)
            vx,vy=xy[-1]-xy[0];unit=np.array([-vy,vx])/np.hypot(vx,vy)
            pts2=xy[:,None,:]+unit[None,None,:]*np.arange(-window,window+1)[None,:,None]
            xs,ys=pts2[:,:,0].round().astype(int),pts2[:,:,1].round().astype(int)
            good=(xs.min(1)>=0)&(ys.min(1)>=0)&(xs.max(1)<w)&(ys.max(1)<h)
            if not good.any():continue
            val=gray[ys[good],xs[good]].astype('float32')
            mn=val.min(1);mx=val.max(1)
            active=(mx-mn>=21)&(mx>153)
            if active.sum()<6:continue
            wt=np.maximum(val-(.45*mx+.55*mn)[:,None],0)
            loc=(wt[:,:,None]*pts2[good]).sum(1)/np.maximum(wt.sum(1,keepdims=True),1)
            ip.extend(loc[active]);wp.extend(uv[good][active])
        if len(ip)<60:break
        hp,_=cv.findHomography(np.float32(wp),np.float32(ip),0)
        if hp is None or np.max(abs(project(hp,CORNERS)-project(best,CORNERS)))>w*.024:break
        val=templatescore(hp[None],field)[0][0]
        if val<.94*scores[pick]:break
        best=hp
    return best,float(templatescore(best[None],field)[0][0])

def draw(im,h):
    for row in project(h,LAYOUT):
        cv.line(im,tuple(row[0].round().astype(int)),tuple(row[1].round().astype(int)),(0,240,240),2,cv.LINE_AA)
    for pt in project(h,CORNERS):
        cv.circle(im,tuple(pt.round().astype(int)),7,(0,0,255),2,cv.LINE_AA)
    return im


"""Ball path extraction from moving bright/chromatic candidates. No fixture-specific inputs."""
import math,bisect
import numpy as np
from autocourt import CORNERS,project
import cv2 as cv

def frameset(data):
    """Interpolate only inside one scene, without bridging long occlusions."""
    f=data['fps'];n=len(data['frames']);w,h=data['size']
    cs={int(t):c for t,c in data['courts'].items() if c[0]>.52}
    ps={int(t):p for t,p in data['persons'].items()}
    C=[None]*n;P=[[None,None] for i in range(n)]
    for lo,hi in zip(data['cuts'],data['cuts'][1:]+[n]):
        ct=[t for t in sorted(cs) if lo<=t<hi]
        if ct:
            shapes=np.float32([cs[i][1] for i in ct])
            quality=np.array([cs[i][0] for i in ct])
            smooth=shapes.copy()
            for k,t in enumerate(ct):
                s=slice(max(0,k-2),k+3);med=np.median(shapes[s],axis=0)
                # Suppress isolated false line fits, preserve smooth camera pans.
                if abs(shapes[k]-med).max()>.09*max(w,h) and abs(shapes[s]-med).mean()<.03*max(w,h):
                    smooth[k]=med;quality[k]=min(.65,quality[k])
                elif np.mean(abs(shapes[s]-med))<4 or abs(shapes[k]-med).max()<7:
                    smooth[k]=med*.8+.2*shapes[k]
            idx=np.arange(lo,hi)
            arr=np.stack([np.interp(idx,ct,row) for row in smooth.reshape(len(ct),8).T],1).astype('float32').reshape(-1,4,2)
            qs=np.interp(idx,ct,quality)
            gap=np.interp(idx,ct,ct)
            for i,t in enumerate(idx):
                j=bisect.bisect_left(ct,t);near=min(abs(t-ct[min(j,len(ct)-1)]),abs(t-ct[max(j-1,0)]))
                if near>1.25*f:continue
                c=arr[i]
                H=cv.getPerspectiveTransform(CORNERS,c)
                if not np.isfinite(H).all() or abs(np.linalg.det(H))<1e-7:continue
                mid=project(H,[[.5,.5]])[0]
                C[t]=(H,float(qs[i]),c,float(mid[1]))
        for side in (0,1):
            ix=[t for t in sorted(ps) if lo<=t<hi and ps[t][side]]
            for k,t in enumerate(ix):
                box,pts=ps[t][side];x=box[1]+.5*box[3];y=box[2]+box[4]
                P[t][side]=[x,y,box[3],box[4],pts]
                if not k:continue
                b=ix[k-1];u,v,a,r,q=P[b][side]
                if t-b>max(2,.34*f) or math.hypot(x-u,y-v)>max(1.15*r,.12*w):continue
                for j in range(b+1,t):
                    m=(j-b)/(t-b);n1=1-m
                    joints=[[round(fx[0]*n1+gx[0]*m),round(fx[1]*n1+gx[1]*m)] if fx and gx else None for fx,gx in zip(q,pts)]
                    P[j][side]=[n1*u+m*x,n1*v+m*y,n1*a+m*box[3],n1*r+m*box[4],joints]
            if ix:
                for t in range(max(lo,ix[0]-round(.13*f)),ix[0]):P[t][side]=P[ix[0]][side]
                for t in range(ix[-1]+1,min(hi,ix[-1]+1+round(.15*f))):P[t][side]=P[ix[-1]][side]
    return C,P

def prune(data,C,P):
    w,h=data['size']
    rows=[]
    for t,frame in enumerate(data['frames']):
        rec=C[t];out=[]
        if rec:
            c=rec[2];fy=.5*float(c[0,1]+c[1,1]);ny=.5*float(c[2,1]+c[3,1]);fw=float(c[1,0]-c[0,0]);nw=float(c[2,0]-c[3,0]);cx=float(.5*(c[1,0]+c[0,0]))
        else:fy=.32*h;ny=.87*h;fw=.37*w;nw=.76*w;cx=w*.5
        for x,y,s,a,size in frame:
            if x<max(7,.01*w) or x>=w-max(7,.01*w):continue
            depth=(y-fy)/max(100,ny-fy)
            if y<fy-.79*fw or y>ny+.29*h or abs(x-cx)>fw*.95+max(.24,depth)*(.8*nw-.55*fw):continue
            if size<4 and s<48:continue
            if size>140 and a<14 and s<120:continue
            # Downweight pixels inside a moving person without losing real occlusions.
            penalty=0
            for p in P[t]:
                if not p:continue
                px,py,b,r,_=p
                if abs(x-px)<.53*b and py-1.03*r<y<py+3:
                    penalty=max(penalty,1.2 if a<23 else .98)
                elif abs(x-px)<.69*b and py-1.1*r<y<py+6:
                    penalty=max(penalty,.44 if a<23 else .26)
            value=.57+min(1.25,s/115)+min(.63,a/100)-penalty
            if size<6:value-=.22
            out.append((x,y,round(value,3),a))
        rows.append(out[:14])
    return rows

def paths(data,rows,P=None):
    f=data['fps'];w,h=data['size'];n=len(rows)
    scale=max(w,h)/1280;vel=scale*60/f;skip=min(6,max(3,round(.078*f)))
    maxv=vel*54
    # State is (score, frame, candidate, dx, dy, previous state, length).
    states=[];ends=[]
    lastcut=0;cuts=set(data['cuts'])
    for t,row in enumerate(rows):
        if t in cuts:lastcut=t
        state=[]
        for k,(x,y,s,a) in enumerate(row):
            best=[]
            for dt in range(1,min(skip,t-lastcut)+1):
                for l,(xx,yy,b,e) in enumerate(rows[t-dt]):
                    dx=(x-xx)/dt;dy=(y-yy)/dt
                    v=math.hypot(dx,dy)
                    if v>maxv or v<.51*vel:continue
                    if dt>2 and v<1.5*vel:continue
                    reward=s-.57*(dt-1)
                    if v<2.5*vel:reward-=.64
                    top=b+reward-.42;parent=None
                    for q in states[t-dt][l]:
                        du=math.hypot(dx-q[3],dy-q[4])
                        if du>max(4*vel,.53*v+1.4):continue
                        tol=.79*scale+vel*.48+.09*v+.17*dt*vel
                        val=(min(q[0],21)+.14*max(0,q[0]-21))+reward+.48-1.53*(du/tol)**1.4
                        if val>top:top=val;parent=q
                    if parent is None:parent=(b,t-dt,l,dx,dy,None,1)
                    if top>.3:best.append((top,t,k,dx,dy,parent,parent[6]+1))
            if best:
                best.sort(reverse=True,key=lambda q:q[0])
                selected=[]
                for q in best:
                    if any(math.hypot(q[3]-a[3],q[4]-a[4])<.9*max(vel,1) for a in selected):continue
                    selected.append(q)
                    if len(selected)>=3:break
                if best[0][6]>=3 and best[0][0]>4.6:ends.append(best[0])
                state.append(selected)
            else:state.append([])
        states.append(state)
    used=set();got=[]
    for q in sorted(ends,key=lambda r:-(r[0]+.9*r[6])):
        if q[1] in used:continue
        seq=[]
        while q and q[1] not in used:
            seq.append((q[1],*rows[q[1]][q[2]]));q=q[5]
        if len(seq)<3:continue
        while seq and seq[-1][3]<.64:seq.pop()
        if len(seq)<3:continue
        seq.reverse()
        dt=seq[-1][0]-seq[0][0]
        span=sum(math.hypot(a[1]-b[1],a[2]-b[2]) for a,b in zip(seq,seq[1:]))
        chrom=sum(p[4]>23 for p in seq)/len(seq);val=sum(p[3] for p in seq)/len(seq)
        if (span<max(9*scale,dt*vel*1.45) and chrom<.4) or val<.77:continue
        if span<dt*vel*1.05 or (span<dt*vel*1.8 and val<1.28):continue
        if chrom<.34 and (len(seq)<max(5,round(f*.086)) or span<max(12*scale,dt*vel*1.66)):continue
        if chrom<.1 and val<1.08:continue
        if P is not None:
            covered=0
            for t,x,y,weight,color in seq:
                p=P[t][0]
                if p and abs(x-p[0])<.66*p[2] and p[1]-1.05*p[3]<y<p[1]+.02*p[3]:covered+=1
            if covered>.66*len(seq) and (span<dt*vel*6.8 and val<1.67 or val<1.22):continue
        got.append(seq);used.update(range(seq[0][0],seq[-1][0]+1))
    return sorted(got,key=lambda q:q[0][0])

def inspect(data):
    C,P=frameset(data)
    rows=prune(data,C,P)
    return C,P,rows,paths(data,rows,P)


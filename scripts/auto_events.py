"""Find stroke and bounce candidates from ball tracks, player proximity and optional sound."""
import math,bisect
import cv2 as cv
import numpy as np
from autocourt import project
from autotrack import inspect

def refine(data,paths):
    f=data['fps'];scale=max(data['size'])/1280
    centers={r[0]:r[1:3] for seg in paths for r in seg}
    cuts=data['cuts'][1:];frames=data['frames']
    # For an occlusion, search near a cubic prediction but retain only observed points.
    ts=sorted(centers)
    for j,(a,b) in enumerate(zip(ts,ts[1:])):
        dt=b-a
        if dt<=1 or dt>.62*f or any(a<t<=b for t in cuts):continue
        start=np.float32(centers[a]);end=np.float32(centers[b]);delta=end-start
        if np.linalg.norm(delta)>dt*scale*60/f*44:continue
        m=(delta/dt);v=m;u=m
        if dt>.12*f:
            t=ts[max(0,j-3)];z=ts[min(len(ts)-1,j+4)]
            if t<a and a-t<.17*f:v=(start-np.float32(centers[t]))/(a-t)
            if z>b and z-b<.17*f:u=(np.float32(centers[z])-end)/(z-b)
        cand=[]
        for k in range(a+1,b):
            if not frames[k]:continue
            r=(k-a)/dt
            xy=start+(3-2*r)*r*r*delta+r*(1-r)*dt*((1-r)*v-r*u)
            e=math.inf;hit=None
            for x,y,s,clr,sz in frames[k]:
                err=math.hypot(x-xy[0],y-xy[1])
                if err<e:e=err;hit=(x,y)
            lim=(3.4+min(4,.13*dt))*scale
            if e<=lim:cand.append((k,hit))
        if dt<=.18*f or len(cand)>max(2,dt*.24):
            for k,hit in cand:centers[k]=hit
    # Extend both ends through dim or partially obstructed views. Never bridge a cut.
    for reverse in (False,True):
        ts=sorted(centers,reverse=reverse);sgn=-1 if reverse else 1
        for j in range(3,len(ts)):
            a=ts[j];b=ts[j-3]
            if abs(a-b)>.14*f or j+1<len(ts) and abs(a-ts[j+1])<=2:continue
            v=np.subtract(centers[a],centers[b])/(a-b)
            sp=np.linalg.norm(v)
            if sp<1*scale or sp>50*60/f*scale:continue
            active=a
            for k in range(a+sgn,a+sgn*(round(.25*f)+1),sgn):
                if not 0<=k<len(frames) or k in centers or abs(k-active)>.093*f+1 or any(min(k,a)<t<=max(k,a) for t in cuts):break
                guess=np.add(centers[active],v*(k-active))
                if not frames[k]:continue
                err,x,y=min((math.hypot(x-guess[0],y-guess[1]),x,y) for x,y,*_ in frames[k])
                if err<(1.45+.49*abs(k-active))*scale+.10*sp:
                    v=.52*v+.48*np.subtract((x,y),centers[active])/(k-active)
                    centers[k]=(x,y);active=k
    return centers

def make_curve(data,centers):
    n=len(data['frames']);f=data['fps'];scale=max(data['size'])/1280
    xy=np.full((n,2),np.nan);flag=np.zeros(n,'int8')
    for t,p in centers.items():xy[t]=p;flag[t]=2
    ts=sorted(centers)
    for a,b in zip(ts,ts[1:]):
        if b<=a+1 or b-a>max(3,.16*f) or any(a<t<=b for t in data['cuts']):continue
        if math.dist(centers[a],centers[b])/(b-a)>scale*(60/f)*39:continue
        xy[a+1:b]=np.linspace(centers[a],centers[b],b-a+1)[1:-1]
        flag[a+1:b]=1
    return xy,flag

def choose(candidates,width):
    keep=[]
    for entry in sorted(candidates,reverse=True,key=lambda q:q[0]):
        if not any(abs(entry[1]-a[1])<width for a in keep):keep.append(entry)
    return sorted(keep,key=lambda q:q[1])

def sound_near(audio,t,f,lo=-.06,hi=.36):
    return max([(val,bass,at*f-t) for at,val,bass in audio if lo*f<=at*f-t<=hi*f],default=(0,0,0))

def camera(data,C):
    c=[r[2] for r in C if r]
    if not c:return 'unknown'
    q=np.asarray(c)
    return 'low' if np.median((q[:,2,0]-q[:,3,0])/(q[:,1,0]-q[:,0,0]))>3.8 else 'high'

def reach(p,x,y):
    if not p:return 4
    u,v,w,r,_=p
    return math.hypot((x-u)/max(.52*r,w*.56,22),(y-v+.56*r)/max(.57*r,23))

def reversals(data,C,P,xy,flag,audio):
    """Intersect incoming and outgoing tracks at a possible occluded stroke."""
    f=data['fps'];sc=max(data['size'])/1280
    raw=np.flatnonzero(flag==2);out=[]
    for l,r in zip(raw,raw[1:]):
        l=int(l);r=int(r)
        if r-l<2 or r-l>.46*f or any(l<cut<=r for cut in data['cuts']):continue
        n=max(3,round(.085*f))
        if l<n or r+n>=len(P) or min(flag[l-n:l+1])==0 or min(flag[r:r+n+1])==0:continue
        v=(xy[l]-xy[l-n])/n;u=(xy[r+n]-xy[r])/n
        if v[1]*u[1]>=0 or abs(v[1]-u[1])*f/sc<110:continue
        side=int(v[1]<0)
        if min(abs(v[1]),abs(u[1]))*f/sc<20:continue
        delta=xy[r]-xy[l]-u*(r-l);dv=v-u
        estimate=l+float(delta@dv/(dv@dv))
        if not l-2<=estimate<=r+2:continue
        t=int(np.clip(round(estimate),l,r))
        # A gap typically opens as the ball passes the person. Bias the intersection
        # toward a visible stroke-height endpoint instead of a long free extrapolation.
        if side and r-l>=.19*f:
            supported=[]
            for tick in (l,r):
                p=P[tick][side]
                if not p:continue
                dx=abs(xy[tick,0]-p[0])/p[3];dy=(p[1]-xy[tick,1])/p[3]
                if .38<dy<1.20 and .24<dx<1.05:
                    supported.append((abs(t-tick)+f*.18*abs(.62-dy),tick))
            if supported:
                _,edge=min(supported)
                if abs(t-edge)<=.14*f:t=int(round(.33*t+.67*edge))
        a=xy[l]+v*(t-l);b=xy[r]+u*(t-r)
        err=math.dist(a,b)/sc
        if err>max(24,3.6*(r-l)):continue
        w=(t-l)/(r-l)
        x,y=a*(1-w)+b*w
        p=P[t][side]
        if not p or reach(p,x,y)>2.73 or not .09*p[3]<p[1]-y<1.44*p[3]:continue
        sound,bass,lag=sound_near(audio,t,f)
        if r-l>.3*f and not sound and err>18:continue
        val=3.2+min(1.2,sound)-.018*err-.58*(r-l)/f
        out.append((float(val),t,side,'gap',float(lag)))
        # Only draw across short traces with a well-constrained turn.
        if r-l<=.12*f and err<25 and l<t<r:
            xy[l+1:t+1]=np.linspace(xy[l],(x,y),t-l+1)[1:]
            xy[t+1:r]=np.linspace((x,y),xy[r],r-t+1)[1:-1]
    return out

def hits_high(data,C,P,xy,flag,audio):
    n=len(P);f=data['fps'];w,h=data['size'];sc=max(w,h)/1280.
    cand=reversals(data,C,P,xy,flag,audio)
    g=max(3,round(.13*f))
    for t in np.flatnonzero(flag):
        t=int(t)
        if t<2 or t>=n-2:continue
        x,y=xy[t]
        mid=C[t][3] if C[t] else h*.5
        side=int(y<mid)
        if not P[t][side]:continue
        player=P[t][side];px,py,pw,ph,pts=player
        dist=reach(player,x,y)
        if dist>2.7 or y>py+.035*ph:continue
        if abs(py-y)<.12*ph or py-y>1.48*ph:continue
        sign=1-2*side
        before=[j for j in range(max(0,t-g),t) if flag[j]]
        after=[j for j in range(min(n-1,t+g),t,-1) if flag[j]]
        a=before[0] if len(before)>=2 else t
        b=after[0] if len(after)>=2 else t
        # Do not interpret a jump between two unrelated blobs as a racket reversal.
        if any(flag[z] and flag[z+1] and math.dist(xy[z],xy[z+1])>max(54,62*60/f)*sc for z in range(a,b)):continue
        incoming=sign*(y-xy[a,1])/sc;outgoing=sign*(y-xy[b,1])/sc
        if any(a<z<=b for z in data['cuts']):continue
        if (incoming<5 and outgoing<6) or min(incoming,outgoing)<-5:continue
        if a!=t and b!=t and sign*y+1.2<max(sign*xy[j,1] for j in before+after):continue
        sound,bass,lag=sound_near(audio,t,f)
        has2=incoming>4 and outgoing>5
        strong_approach=not side and incoming>.24*ph and outgoing>=0 and .28*ph<py-y<1.05*ph
        if not has2 and sound<.36 and not strong_approach and (audio or (not side and incoming<12 and outgoing<15) or dist>1.92):continue
        if not has2 and ((t<g and outgoing<10) or (t>n-g and incoming<10)):continue
        if not has2 and not sound and side and py-y<.28*ph:continue
        if not has2 and not sound and side and py-y<.47*ph and abs(px-x)<.38*ph:continue
        score=min(1.65,max(incoming,outgoing)/23)+.80*min(1.6,max(0,min(incoming,outgoing))/16)+.67*min(sound,1.25)+.48*(flag[t]==2)-.28*dist
        # In a serve the ball can be above the player's head.
        if not side and .2*ph<py-y<1.72*ph and x>=0:score+=.32
        if has2:score+=.7
        if score>=(1.05 if audio else .71):cand.append((float(score),t,side,'turn' if has2 else 'edge',float(lag)))
    good=choose(cand,.52*f)
    lags=[lag for score,t,side,source,lag in good if source=='turn' and -.035*f<=lag<=.34*f and lag!=0]
    lag=float(np.median(lags)) if lags else .11*f
    # A one-sided track can end a few frames early. Estimate contact only within a small bound.
    for j,(score,t,side,source,dt) in enumerate(good):
        if source!='edge' or not dt:continue
        offset=int(round(np.clip(dt-lag,-.035*f,.04*f)))
        target=max(0,min(n-1,t+offset))
        if (offset>0 and not flag[min(t+1,n-1)]) or (offset<0 and not flag[max(0,t-1)]):
            good[j]=(score,target,side,source,dt-offset)
    # Rescue weak events near a cut or occlusion. Require a nearby track and an active player.
    for at,val,bass in audio:
        if val<.49:continue
        t=round(at*f-lag)
        if t<1 or t>=n-1 or any(abs(t-entry[1])<.53*f for entry in good):continue
        if t>g and t+g<n and flag[t-g] and flag[t] and flag[t+g] and (xy[t-g,1]-xy[t,1])*(xy[t,1]-xy[t+g,1])>0:continue
        slots=[]
        for side in (0,1):
            p=P[t][side]
            if not p:continue
            for z in range(max(0,t-round(f*.27)),min(n,t+round(f*.27)+1)):
                if not flag[z] or any(min(z,t)<k<=max(t,z) for k in data['cuts']):continue
                x,y=xy[z];d=reach(p,x,y)
                if d>2.56 or y>p[1]-.08*p[3] or y<p[1]-1.37*p[3]:continue
                if (not side and y<(C[t][3] if C[t] else h*.48)) or (side and y>(C[t][3] if C[t] else h*.53)):continue
                slots.append((d+abs(z-t)/f*2,side))
        if slots:
            closest,side=min(slots)
            if closest<2.48 and val>.55:
                good.append((float(1+.4*val-.15*closest),int(t),side,'sound',lag))
    return choose(good,.5*f)

def hits_low(data,C,P,xy,flag,audio):
    """Low camera hides far impacts. Prioritize the near player."""
    f=data['fps'];n=len(P)
    base=max(1.,float(np.percentile([a[1] for a in audio],86))) if audio else 1.
    cand=[]
    for at,val,bass in audio:
        if val<.6 or (val<.55*base and bass<.39):continue
        t=int(round((at-.058)*f))
        if t<=0 or t>=n-1:continue
        p=P[t][0]
        if not p:
            if val>1.32 and bass>.66:cand.append((1.,t,0,'sound',0))
            continue
        if not C[t] and val<1.25:continue
        vis=[(reach(p,*xy[j]),j) for j in range(max(0,t-round(.12*f)),min(n,t+round(.12*f)+1)) if flag[j]==2]
        dist,z=min(vis,default=(9,t))
        edge=p[0]<.18*data['size'][0] or p[0]>.82*data['size'][0]
        if val<.55*base and (val<.8 or (not edge and dist>1.45 and not any(math.hypot(x-p[0],y-p[1]+p[3]*.5)<.64*p[3] and sat>65 for j in range(max(0,t-2),min(t+2,n)) for x,y,s,sat,_ in data['frames'][j])) or (edge and bass<.44)):continue
        # A weak sound with the ball continuing straight through a ground bounce is not a swing.
        if val<.55*base and 2<t<n-3 and all(flag[t-2:t+4]):
            va=xy[t]-xy[t-2];vb=xy[t+3]-xy[t+1]
            if va[1]>.11*p[3] and vb[1]<-.08*p[3] and abs(va[0]-vb[0])<.045*p[3]:continue
        mode='sound'
        if dist<2.4:
            values=[(j,xy[j]) for d,j in vis if d<2.75]
            mode='edge'
            for j,pt in values:
                if abs(t-j)>.05*f or j<=0 or j+1>=n or not flag[j-1] or not flag[j+1]:continue
                a=pt-xy[j-1];b=xy[j+1]-pt
                if np.linalg.norm(a-b)>max(7,.037*p[3]):
                    t=j;mode='turn';break
        if val<.55*base and not edge:mode='soft'
        score=1.05+.56*min(val,2)+.36*min(bass,1)+.8*(mode!='sound')+.57*(mode=='turn')
        cand.append((float(score),int(t),0,mode,0))
    if not audio:
        for t in range(2,n-2):
            if not flag[t] or not P[t][0] or not flag[t-2] or not flag[t+2]:continue
            p=P[t][0]
            if reach(p,*xy[t])>2 or xy[t,1]>p[1]-.14*p[3]:continue
            va=xy[t]-xy[t-2];vb=xy[t+2]-xy[t]
            if np.linalg.norm(va-vb)>.19*p[3] and va@vb<.25*np.linalg.norm(va)*np.linalg.norm(vb):cand.append((1.2,t,0,'turn',0))
    return choose(cand,.70*f)

def ground(c,x,y):
    if not c:return None
    try:
        uv=project(np.linalg.inv(c[0]),[[x,y]])[0]
        if not np.all(np.isfinite(uv)):return None
        return [float(q) for q in uv]
    except np.linalg.LinAlgError:return None

def bounce(data,C,xy,flag,hit,next_t,low):
    score,t,side,mode,_=hit
    f=data['fps'];r=max(4,round(.13*f));n=len(C);sc=max(data['size'])/1280
    earliest=t+max(round(.23*f),3);latest=min(next_t-round(.10*f),n-2,t+round(2.25*f))
    if low:latest=min(latest,t+round(1.55*f));earliest=max(earliest,t+round(.46*f))
    choices=[]
    for j in range(earliest,latest+1):
        if not flag[j] or not C[j]:continue
        x,y=xy[j];uv=ground(C[j],x,y)
        if not uv or not -.22<=uv[0]<=1.22 or not (-.20<=uv[1]<.50 if side==0 else .5<uv[1]<=1.18):continue
        if any(t<cut<=j+r for cut in data['cuts']):continue
        a=[i for i in range(max(t+1,j-r),j) if flag[i]]
        b=[i for i in range(j+1,min(next_t,j+r+1,n)) if flag[i]]
        if len(a)<max(2,.43*r) or len(b)<max(2,.43*r):continue
        if not any(flag[k]==2 for k in a) or not any(flag[k]==2 for k in b):continue
        # Empirical kink: gravity changes velocity gradually, ground contact changes it abruptly.
        pre=xy[a];post=xy[b]
        span=(b[-1]-a[0])/f
        if span<.14:continue
        va=(xy[j]-pre[0])/(j-a[0]);vb=(post[-1]-xy[j])/(b[-1]-j)
        delta=(va-vb)*f/sc
        if delta[1]<max(40,0.12*abs(va[1])*f/sc):continue
        if abs(delta[0])>delta[1]*1.38+68:continue
        if side==0 and (vb[1]*f/sc>-22 or va[1]*f/sc<-140):continue
        if side==1 and (va[1]*f/sc<54 or vb[1]>va[1]*.83):continue
        A=np.abs(pre-xy[j]-np.subtract(a,j)[:,None]*va).mean()
        B=np.abs(post-xy[j]-np.subtract(b,j)[:,None]*vb).mean()
        roughness=(A+B)/sc
        if roughness>6.6:continue
        merit=(delta[1]-.31*abs(delta[0]))/(1+.23*roughness)
        if flag[j]==1:merit*=.85
        choices.append((float(merit),int(j),uv,round(float(roughness),1)))
    if not choices:return None
    val,j,uv,err=max(choices)
    if val<(51 if not low else 85):return None
    return dict(frame=j,uv=[round(v,4) for v in uv],pixel=xy[j].round(1).tolist(),observed=bool(flag[j]==2),fit=round(val),error=err)

def analyze(data,audio):
    C,P,rows,paths=inspect(data)
    centers=refine(data,paths)
    xy,flag=make_curve(data,centers)
    angle=camera(data,C);low=angle=='low'
    hits=(hits_low if low else hits_high)(data,C,P,xy,flag,audio)
    results=[]
    for i,hit in enumerate(hits):
        score,t,side,mode,_=hit
        next_t=hits[i+1][1] if i+1<len(hits) else len(P)
        land=bounce(data,C,xy,flag,hit,next_t,low)
        results.append(dict(frame=int(t),side=int(side),evidence=mode,score=round(float(score),2),bounce=land))
    return angle,C,P,xy,flag,results


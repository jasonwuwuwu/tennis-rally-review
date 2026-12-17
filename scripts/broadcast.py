"""Shared observations and edit decisions for continuous playback and MP4 export."""
from pathlib import Path
import math,json
import numpy as np

def reviewed_rally():
    """Resolve the court annotations delivered with the reviewed public example."""
    return json.loads((Path(__file__).resolve().parents[1]/'references/indian-wells.json').read_text('utf-8'))

def reference_edits(d):
    from pace import Pace
    p=Pace(d);xyz={row[0]:row[1:] for row in d['ball_xyz']}
    edits=[]
    for j,s in enumerate(d['shots']):
        side=s['side'];sgn=1-2*side
        h=s['frame'];b,u,v=s['bounce']
        end=[sgn*(u-.5)*8.23,(1-v if side else v)*23.77]
        a=[]
        for t in range(h,b+1):
            x,y,z=xyz[t]
            a.append([round(x*sgn,4),round(11.885-y*sgn,4),z])
        a[-1]=[*end,.033]
        x,y,z=a[0];idx=next(i for i in range(1,len(a)) if a[i][1]<=11.885)
        f=(a[idx-1][1]-11.885)/(a[idx-1][1]-a[idx][1])
        z=a[idx-1][2]*(1-f)+a[idx][2]*f
        nx=a[idx-1][0]*(1-f)+a[idx][0]*f
        top=.914+.156*(nx/6.35)**2
        typ='反手' if '反' in s['stroke'] else '正手' if '正' in s['stroke'] else '发球'
        edits.append(dict(frame=h,type=typ,side=side,landing=[b,*end],world=a,top=top,cross=(idx-1+f)/(b-h),
             peak=round(max(p[2]for p in a),2),gap=round(z-top-.033,2) if z>top+.033 else None,
             speed=round(p.speeds[j]),obs=s['note']))
    return dict(only=True,shots=edits,method='使用样片已校对的站位、球路与首跳。三维球路是单机位估算，球速为触球到首跳的水平均速。')

def player_traces(feet,cuts,frames,fps,low):
    """Smooth sampled feet in contiguous windows. Preserve occlusions and edits."""
    result=[]
    for side,keyed in enumerate(feet):
        if not keyed:result.append([]);continue
        idx=sorted(keyed);raw=np.array([keyed[t][:2] for t in idx],float);arr=[]
        logs=np.searchsorted(sorted(cuts),idx,side='right')
        br=np.flatnonzero((np.diff(idx)>max(2,.24*fps))|(np.diff(logs)!=0))+1
        segs=np.split(np.arange(len(idx)),br)
        for seg in segs:
            if len(seg)<3:continue
            a=seg[0];b=seg[-1]+1
            f=np.asarray(idx[a:b]);uv=raw[a:b]
            # Suppress ankle jitter without treating a missing foot as stationary.
            dt=np.diff(f)/fps
            step=max(1.,float(np.median(dt))*fps)
            radius=min(6,max(1,round(.09*fps/step)))
            win=np.pad(uv,((radius,radius),(0,0)),mode='edge')
            med=np.median(np.lib.stride_tricks.sliding_window_view(win,2*radius+1,axis=0),axis=-1)
            rad=min(9,max(1,round(.16*fps/step)))
            w=np.exp(-.5*(np.arange(-rad,rad+1)/max(.8,.65*rad))**2);w/=w.sum()
            win=np.pad(med,((rad,rad),(0,0)),mode='edge')
            sm=np.column_stack([np.convolve(win[:,c],w,'valid') for c in range(2)])
            # Reject isolated swaps or camera discontinuities, with gaps around the join.
            jump=np.linalg.norm(np.diff(sm,axis=0)*[8.23,23.77],axis=1)>np.maximum(.9,dt*12.)
            unsafe=np.zeros(len(f),bool)
            for mark in np.flatnonzero(jump):unsafe|=np.abs(f-f[mark])<=.18*fps
            for t,q,skip in zip(f,sm,unsafe):
                if skip or not np.isfinite(q).all():continue
                arr.append([int(t),round(float(q[0]),5),round(float(q[1]),5)])
        result.append(arr)
    return result

def court3(p,side):
    sg=1-2*side
    return [round(p[0]*sg,4),round((11.885-p[1])*sg,4),round(p[2],4)]
def path_of(r):
    m=r.get('model') or {}
    if m.get('path'):return m['path']
    if not m.get('start') or m.get('z0') is None:return []
    x,y=m['start'];u,v=m['end'];n=max(1,r['b']-r['h'])
    return [[x+(u-x)*s,y+(v-y)*s,m['z0']*(1-s)+.033*s+m['curve']*s*(1-s)] for s in (i/n for i in range(n+1))]

def placement(r):
    if r['net']:return '这一拍触网，未计入对场落点。'
    if not r.get('end'):return ''
    x,y=r['end'];lane='中路' if abs(x)<1.36 else '左侧' if x<0 else '右侧'
    if y<0:return '首跳在底线后方，距离约 %.1f 米。'%abs(y)
    if r['type']=='发球':return '发向对场'+lane+'，落点距底线约 %.1f 米。'%y
    return '回球落在对场'+lane+'，距底线约 %.1f 米。'%y

def timeline(shots,F,n,cuts,ref):
    if ref:return ref.get('replays',[]),ref.get('perspective_replay')
    if not shots:return [],None
    def has_path(r):return bool(path_of(r)) and not r['net'] and r.get('speed') is not None
    def good(i):
        r=shots[i]
        return (int(has_path(r)),int(bool(r.get('racket'))),int(bool(r.get('speed'))),r.get('speed') or 0)
    def close(k):return any(abs(shots[j]['h']-shots[k]['h'])<.54*F for j in keep)
    keep=[]
    for k in (0,1):
        cand=[i for i,r in enumerate(shots) if r['k']==k and not close(i) and (has_path(r) or r.get('racket') or r.get('wrist'))]
        if cand:keep.append(max(cand,key=good))
    limit=min(3,max(1,len(shots)//4))
    for i in sorted(range(len(shots)),key=good,reverse=True):
        if len(keep)>=limit:break
        if i not in keep and not close(i) and (has_path(shots[i]) or shots[i].get('racket')):keep.append(i)
    replays=[[shots[j]['a'],shots[j]['b'],j]for j in sorted(keep[:limit]) if shots[j]['b']-shots[j]['a']>.31*F]
    ok=[i for i,r in enumerate(shots) if has_path(r)]
    pairs=[i for i in ok if i+1 in ok and shots[i+1]['h']-shots[i]['b']<=.65*F and not any(shots[i]['h']<cut<=shots[i+1]['b'] for cut in cuts)]
    if pairs:
        a=max(pairs,key=lambda i:abs(shots[i]['speed']-shots[i+1]['speed']))
        return replays,[a,a+1]
    if ok:
        # Compare two real shots separately, cutting the idle period between them.
        a=max(ok,key=lambda i:shots[i]['speed'])
        diff=[i for i in ok if i!=a and shots[i]['k']!=shots[a]['k']]
        if not diff:diff=[i for i in ok if i!=a]
        if diff:
            b=max(diff,key=lambda i:abs(shots[i]['speed']-shots[a]['speed']))
            return replays,sorted([a,b])
        return replays,[a,a]
    return replays,None

def enrich(session,feet,ref=None):
    from pace import Pace
    F=session['fps'];n=session['frames'];low=session['angle']=='low';shots=session['shots']
    traces=ref['players_uv'] if ref else player_traces(feet,session['cuts'],n,F,low)
    if ref:
        if not session.get('date'):session.update(date=ref['date'])
        for t,x,y in ref['ball']:session['balls'][t]=[x,y,0]
    def row(j,r):
        h=r['h'];b=r['b'];k=r['side']
        entry={'frame':h,'side':k,'stroke':r['type'],'note':r['obs']}
        if r['end'] and not r['net']:
            x,y=r['end'];entry['bounce']=[b,.5+(1-2*k)*x/8.23,1-y/23.77 if k else y/23.77]
        if not r.get('reviewed') and placement(r):entry['note']=placement(r)
        if ref:
            s=ref['shots'][j]
            entry.update(stroke=s['stroke'],note=s['note'],insight=s.get('insight',''))
        elif r.get('tip'):entry['insight']=r['tip']
        entry['kmh']=r.get('speed')
        if r.get('speed') and r.get('duration'):
            entry['seconds']=r['duration']
            entry['metres']=round(math.dist(r['model']['start'],r['end']),1) if r['model'] else round(r['speed']*r['duration']/3.6,1)
            if ref:
                from pace import horizontal
                s=ref['shots'][j]
                entry['metres']=round(horizontal(s['contact_uv'],s['bounce'][1:]),1)
        if r.get('net'):entry['net']=True
        return entry
    rows=[row(j,r) for j,r in enumerate(shots)]
    replays,compare=timeline(shots,F,n,session['cuts'],ref)
    runs=[{},{}];peaks=[None]*2;totals=[None]*2;portion=[False]*2
    first=shots[0]['h'] if shots else 0;last=(shots[-1]['b'] if shots[-1]['end'] and not shots[-1]['net'] else shots[-1]['h']) if shots else n-1
    if shots:
        p=Pace(dict(shots=rows,fps=F,players_uv=traces,first=0,last=n-1))
        for side,a in enumerate(p.tracks):
            width=max(1,round(F*.5));grid=np.arange(n);vel=p.runs[side].copy();axes=[8.23,0 if low else 23.77]
            if low and n>width:
                L=np.clip(grid-width//2,0,n-width-1)
                vel=np.where(np.isfinite(vel),abs(a[L+width,0]-a[L,0])*8.23*F*3.6/width,np.nan)
            jumps=np.array(session['cuts'],int);jumps=jumps[jumps>0]
            for c in jumps:vel[np.maximum(0,c-width//2):min(n,c+width//2+1)]=np.nan
            vel/=session.get('timeScale',1.)
            vel[vel>36]=np.nan
            if not ref:
                # A brief detection swap cannot establish a running peak.
                valid=np.flatnonzero(np.isfinite(vel))
                for ids in np.split(valid,np.flatnonzero(np.diff(valid)>1)+1):
                    if len(ids)<max(3,round(F*.14)):vel[ids]=np.nan
                for t in np.flatnonzero(vel>22):
                    half=max(2,round(.12*F))
                    track=a[max(t-half,0):t+half+1]
                    if len(track)<half+2 or not np.isfinite(track).all():
                        vel[t]=np.nan;continue
                    step=np.linalg.norm((track[-1]-track[0])*axes)*F*3.6/(len(track)-1)
                    if step<vel[t]*.48 or step>40:vel[t]=np.nan
            for i,q in enumerate(a):
                if np.isfinite(q).all():
                    runs[side][i]=[round(float(q[0]),5),round(float(q[1]),5),round(float(vel[i]),1) if np.isfinite(vel[i]) else None]
            valid=np.isfinite(vel[first:last+1]);arr=vel[first:last+1][valid]
            if len(arr):peaks[side]=round(float(np.max(arr)),1)
            # Distance over valid spans only. Decimate automatic tracks to suppress per-frame jitter.
            stride=1 if ref else max(1,round(F*.22))
            frames=list(range(first,last,stride))+[last]
            dist=0.;seen=0
            for i,j in zip(frames,frames[1:]):
                if not np.isfinite(a[i:j+1]).all() or np.any((jumps>i)&(jumps<=j)):continue
                step=float(np.linalg.norm((a[j]-a[i])*axes))
                if step>10.5*(j-i)/F+.08:continue
                dist+=step;seen+=j-i
            if seen>=min(.5*F,last-first) and seen>0:
                totals[side]=round(dist,1);portion[side]=seen<last-first
        for r in shots:r['run']=[q.get(r['h'],[None,None,None])[2] for q in runs]
    xyz={}
    if ref:xyz={r[0]:r[1:]for r in ref['ball_xyz']}
    else:
        for r in shots:
            path=path_of(r)
            if len(path)>1:
                for t in range(r['h'],r['b']+1):
                    k=round((t-r['h'])*(len(path)-1)/max(1,r['b']-r['h']))
                    xyz[t]=court3(path[k],r['side'])
    spec=ref or {}
    film=dict(runs=runs,positions=traces,xyz=xyz,rows=rows,peaks=peaks,totals=totals,part=portion,low=low,
        clips=replays,compare=compare,first=first,last=last,score=spec.get('score') or '   ·   '.join(session['players']),
        source=spec.get('footage_credit',''),credit=spec.get('credit',''),event=spec.get('round',''),
        headline=spec.get('pace_headline') or ('练球复盘' if len(set(r['side']for r in shots))<=1 else '回合复盘'),
        result=bool(spec.get('result')),tail=min(n-1,spec.get('last',n-1)),isReference=bool(ref))
    session['film']=film
    return session


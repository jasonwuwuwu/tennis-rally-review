"""Estimate planar speeds from independently checked court coordinates. Optionally export a CSV."""
from pathlib import Path
import json, argparse,csv,math
import numpy as np

SCALE=np.array([8.23,23.77])
def horizontal(a,b):
    if np.shape(a)!=(2,) or np.shape(b)!=(2,):raise ValueError('Expected two court coordinates u, v')
    s=float(np.linalg.norm((np.asarray(a,float)-np.asarray(b,float))*SCALE))
    if not math.isfinite(s):raise ValueError('Non-finite coordinates')
    return s

def valid(t):
    return t is not None and math.isfinite(float(t))

def display(t,digits=0,missing='—'):
    return f'{t:.{digits}f}' if valid(t) else missing

class Pace:
    def __init__(self,d):
        self.d=d; self.shots=d['shots']; self.F=float(d['fps']); self.first=d['first']; self.last=d['last']
        self.speeds=[];self.dist=[];self.flight=[]
        if self.F<=0:raise ValueError('FPS must be positive')
        for j,s in enumerate(self.shots):
            b=s.get('bounce')
            u=s.get('contact_uv')
            if b and not s['frame']<b[0]<(self.shots[j+1]['frame'] if j+1<len(self.shots) else self.last+1):
                raise ValueError(f'Invalid first bounce for shot {j+1}')
            dt=(b[0]-s['frame'])/self.F if b else None
            dist=horizontal(b[1:],u) if b and u is not None else None
            self.flight.append(dt)
            self.dist.append(dist)
            self.speeds.append(dist/dt*3.6 if dist is not None else None)
        self.start=self.shots[0]['frame']
        self.stop=self.shots[-1].get('bounce',[self.shots[-1]['frame']])[0]
        self.tracks=[];self.runs=[];self.peaks=[];self.totals=[]
        paths=d.get('players_uv',[[],[]])
        if len(paths)!=2:raise ValueError('Expected two player tracks')
        grid=np.arange(self.first,self.last+1)
        for raw in paths:
            uv=np.full((len(grid),2),np.nan)
            if len(raw)>1:
                arr=np.array(raw,float)
                if arr.ndim!=2 or arr.shape[1]!=3 or not np.isfinite(arr).all() or np.min(np.diff(arr[:,0]))<=0:raise ValueError('Invalid player track')
                for chunk in np.split(arr,np.where(np.diff(arr[:,0])>self.F*.25+1e-6)[0]+1):
                    keep=(grid>=chunk[0,0])&(grid<=chunk[-1,0])
                    for j in [0,1]:uv[keep,j]=np.interp(grid[keep],chunk[:,0],chunk[:,j+1])
            self.tracks.append(uv)
            # Sliding 0.5 s displacement, not individual ankle speed. Do not span gaps.
            run=np.full(len(grid),np.nan)
            width=max(1,round(self.F*.5))
            if len(grid)>width:
                i=np.arange(len(grid))
                lo=np.clip(i-width//2,0,len(grid)-width-1);hi=lo+width
                gaps=np.r_[0,np.cumsum(~np.isfinite(uv[:,0]))]
                keep=gaps[hi+1]==gaps[lo]
                run[keep]=np.linalg.norm((uv[hi[keep]]-uv[lo[keep]])*SCALE,axis=1)*self.F*3.6/width
            self.runs.append(run)
            seg=uv[self.start-self.first:self.stop-self.first+1]
            total=np.sum(np.linalg.norm(np.diff(seg,axis=0)*SCALE,axis=1)) if len(seg)>1 else None
            self.totals.append(float(total) if valid(total) else None)
            q=run[self.start-self.first:self.stop-self.first+1]
            self.peaks.append(float(np.nanmax(q)) if np.isfinite(q).any() else None)
    def at(self,who,frame):
        return self.runs[who][frame-self.first] if self.first<=frame<=self.last else None
    def export(self,dest):
        with open(dest,'w',encoding='utf-8-sig',newline='') as f:
            out=csv.writer(f)
            out.writerow(['拍次','球员','击球','触球帧','首跳帧','触球时间(s)','飞行时间(s)','水平距离估算(m)','水平平均球速估算(km/h)']+[p+'触球时段跑速估算(km/h)' for p in self.d['players']]+['分析'])
            for j,s in enumerate(self.shots):
                t=s['frame'];k=s.get('bounce',[''])[0]
                out.writerow([j+1,self.d['players'][s['side']],s['stroke'],t,k,display(t/self.F,2),display(self.flight[j],2,''),display(self.dist[j],1,''),display(self.speeds[j],0,'')]+[display(self.at(who,t),1,'') for who in (0,1)]+[s['note']])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('review',type=Path);p.add_argument('csv',type=Path)
    a=p.parse_args()
    if a.review.resolve()==a.csv.resolve():p.error('Choose a separate output')
    stats=Pace(json.loads(a.review.read_text('utf-8-sig')))
    stats.export(a.csv)
    print('Mean horizontal ball speed in km/h:',[display(v) for v in stats.speeds])
    print('Peak running speed in km/h:',[display(v,1) for v in stats.peaks])
    print('Distance in metres:',[display(v,1) for v in stats.totals])


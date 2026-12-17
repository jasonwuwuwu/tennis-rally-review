"""Single-camera estimates between the player ground position and a supported first bounce."""
import bisect,math
from statistics import median
import numpy as np
import cv2 as cv
from autocourt import project,CORNERS

def meanpt(seq):
    p=[q for q in seq if q]
    if p:return [sum(r[0] for r in p)/len(p),sum(r[1] for r in p)/len(p)]

def court_at(courts,t,rate):
    if not courts[0]:return None
    ticks,rows=courts
    j=bisect.bisect_left(ticks,t)
    i=min([max(0,j-1),min(len(ticks)-1,j)],key=lambda k:abs(ticks[k]-t))
    if abs(ticks[i]-t)>.23*rate:return None
    return rows[i]

def locate(a,x,y):
    if not a:return None
    try:u,v=project(a[0],[[x,y]])[0]
    except cv.error:return None
    if not np.isfinite([u,v]).all():return None
    return (float(u),float(v))

def ground_chart(rows):
    ticks=[];charts=[]
    for t,c,fit,beyond in rows:
        if fit<.61:continue
        h=cv.getPerspectiveTransform(np.float32(c),CORNERS)
        if not np.isfinite(h).all():continue
        fy=.5*(c[0][1]+c[1][1]);ny=.5*(c[2][1]+c[3][1])
        fw=c[1][0]-c[0][0];nw=c[2][0]-c[3][0]
        if ny-fy<34 or min(fw,nw)<55:continue
        ticks.append(t);charts.append((h,fy,ny,fw,nw,fit))
    return ticks,charts

def pixels_per_m(a,y):
    if not a:return None
    h,fy,ny,fw,nw,fit=a
    width=fw+(nw-fw)*(y-fy)/(ny-fy)
    return width/8.23 if 65<width<3600 else None

def ground_body(joints,plane,side):
    if not joints or not plane:return None
    hip=meanpt(joints[6:8]);ank=[p for p in joints[10:12] if p]
    if not hip or not ank:return None
    ay=max(q[1] for q in ank)
    if ay-hip[1]<9:return None
    y=ay+.083*(ay-hip[1])
    uv=locate(plane,hip[0],y)
    if not uv or not -.55<uv[0]<1.55 or not -.56<uv[1]<1.56 or (side==0 and uv[1]<.34) or (side==1 and uv[1]>.65):return None
    ppm=pixels_per_m(plane,y)
    if not ppm:return None
    return (uv[0],uv[1],y,ppm)

def body_position(rows,t,h):
    selected=[rows[k] for k in range(t-h,t+h+1) if k in rows]
    if len(selected)<max(2,.55*h):return None
    return tuple(median(v) for v in zip(*selected))

def lateral(rows,t,f,cuts):
    start=t-round(.51*f);end=t+round(.09*f)
    if any(start<a<=end for a in cuts):return None
    span=max(2,round(.08*f))
    ts=sorted(k for k in range(max(0,start),end+1) if k in rows)
    if len(ts)<max(4,round(.23*f)) or ts[-1]-ts[0]<.32*f:return None
    k1,k2=ts[0]+span//2,ts[-1]-span//2
    if k2-k1<.25*f:return None
    a=body_position(rows,k1,span);b=body_position(rows,k2,span)
    if not a or not b:return None
    v=abs(a[0]-b[0])*8.23*f*3.6/(k2-k1)
    if v>34 or abs(a[1]-b[1])>.25:return None
    return round(float(v),1)

def estimate_ball(t,f,side,land,feet,ball,chart,low,cuts):
    if not land or not land.get('uv'):return None,'未定位首跳'
    if not feet:return None,'击球站位不清'
    j,x,y=land['frame'],land['x'],land['y'];u,v=land['uv']
    duration=(j-t)/f
    if any(t<k<=j for k in cuts):return None,'球路跨镜头'
    if not .30<=duration<=2.1:return None,'飞行时间不稳定'
    if not -.16<=v<=1.16 or not -.2<=u<=1.2:return None,'落点超出校准范围'
    if (not side and v>.50) or (side and v<.50):return None,'落点半场不符'
    impact=court_at(chart,t,f);bounce=court_at(chart,j,f)
    if not impact or not bounce or min(impact[-1],bounce[-1])<.625:return None,'场线不清'
    q,r,foot_y,ppm=feet
    # Only take lateral displacement at player depth. Never apply a ground homography to a flying ball.
    if ball:
        uv=locate(impact,ball[0],foot_y)
        if uv and abs(uv[0]-q)<=.34:q=uv[0]
    r+=(-1 if not side else 1)*.36/23.77
    dist=math.hypot((q-u)*8.23,(r-v)*23.77)
    if not 6<dist<35:return None,'距离不稳定'
    speed=dist*3.6/duration
    if not 18<=speed<=230:return None,'距离与时长不匹配'
    dy=3.2 if low else 2.
    diffs=[]
    for pm in (-1.,1.):
        xy=locate(bounce,x,y+dy*pm)
        if xy:diffs.append(abs(xy[1]-v)*23.77)
    if not diffs:return None,'场线不清'
    delta=max(diffs)+(.95 if low else .7)
    lag=(2.1 if low else 1.6)/f
    low_v=max(0,(dist-delta)*3.6/(duration+lag));high_v=(dist+delta)*3.6/max(.25,duration-lag)
    if high_v-low_v>max(.66*speed,40):return None,'透视误差大'
    return dict(value=round(speed),range=[round(low_v),round(high_v)],distance=round(dist,1),flight=round(duration,2)),''

def enhance(tags,review):
    features=tags['analysis'];f=float(tags['fields'][5]);origin=features.get('origin',0.)
    idx=lambda sec:round((sec-origin)*f)
    charts=ground_chart(features['courts']);poses={i:[a,b] for i,a,b in features['bones']}
    feet=[{},{}];low=features['angle']=='low';cuts=features['cuts']
    for t,players in poses.items():
        plane=court_at(charts,t,f)
        for side,person in enumerate(players):
            entry=ground_body(person,plane,side)
            if entry:feet[side][t]=entry
    land={p['event']:{**p,'frame':idx(p['t'])} for p in tags['points'] if p['kind']=='land' and p.get('uv') is not None}
    balls={idx(p['t']):(p['x'],p['y']) for p in tags['points'] if p['kind']=='ball' and not p.get('inferred')}
    shots={s['frame']:s for s in review['shots']}
    for e in tags['events']:
        i=idx(e['t']);side=e['side'];b=land.get(e['id'])
        foot=body_position(feet[side],i,max(2,round(.15*f)))
        if not foot:foot=body_position(feet[side],i,max(3,round(.29*f)))
        close=next((balls[j] for k in range(round(.055*f)+1) for j in (i-k,i+k) if j in balls),None)
        if e['reason'] in ('soft','sound'):close=None
        speed,missing=estimate_ball(i,f,side,b,foot,close,charts,low,cuts)
        # The full-frame detector may still have a reliable foot point when the
        # sparse joint sample at impact is occluded. Reuse only a high-angle,
        # court-validated estimate from the first pass, never across a camera cut.
        original=e['speeds'][1]
        if (not speed and missing=='击球站位不清' and original and b and features['angle']=='high'
            and not any(i<k<=b['frame'] for k in cuts)):
            duration=(b['frame']-i)/f
            if .31<duration<2.1 and 6<original*duration/3.6<35:
                speed=dict(value=original,distance=round(original*duration/3.6,1),flight=round(duration,2))
                missing=''
        if not e['ok']:speed,missing=None,'待核对击球'
        if features['angle']=='unknown':speed,missing=None,'场线不清'
        q=dict(ball=speed,ballWhy=missing,movement=['横移' if low else '跑速']*2)
        e['speeds'][1]=speed['value'] if speed else None
        if e['ok'] and low:
            for j in (0,1):e['speeds'][j*2]=lateral(feet[j],i,f,cuts)
        if not e['ok']:e['speeds']=[None,None,None]
        if speed:
            note=f"触球至首跳  {speed['flight']:.2f} 秒   ·   水平距离约 {speed['distance']:.1f} 米"
        else:note=missing+'，本拍未估算球速。'
        e.update(insight=q,note=note)
        if i in shots:shots[i].update(speeds=e['speeds'],note=note,insight=q)
    features['basic']=False
    review['source']='横移与首跳前水平球速为估计' if low else '跑速与首跳前水平球速为估计'
    return tags,review

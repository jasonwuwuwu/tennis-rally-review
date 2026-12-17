"""Screened estimates of the vertical-plane spin component from raw, calibrated ball rays.

This code never uses the display arc or a wrist speed as a spin observation.
See references/spin.md for units, assumptions and invalid cases.
"""
import math
import numpy as np
from insights import court_at

def provided(edit):
    value=edit.get('rpm')
    if value is None:return None
    source=edit.get('rpmSource')
    if not isinstance(source,str) or not source.strip():
        raise ValueError('转速必须注明仪器、逐帧数圈或其他估算来源 rpmSource。')
    if not isinstance(value,list):value=[value,value]
    if (len(value)!=2 or not all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=30000 for v in value)
            or value[0]>value[1]):
        raise ValueError('rpm 需为非负转速或从小到大的范围。')
    return dict(rpm=[round(v) for v in value],rpmSource=source.strip(),rpmMode='supplied')

def camera_from_plane(chart,extent):
    """Recover a candidate optical centre only from stable, rectangular, calibrated court views."""
    if len(chart[0])<4:return None
    x,y,w,h=extent;mid=np.array([x+w/2,y+h/2]);centres=[]
    ground=np.array([[1/8.23,0,.5],[0,1/23.77,0],[0,0,1.]])
    for row in chart[1][::max(1,len(chart[1])//30)]:
        if row[5]<.80:continue
        try:
            H=np.linalg.solve(row[0],ground);a,b=H[:,0],H[:,1]
            u=a[:2]-mid*a[2];v=b[:2]-mid*b[2];d=b[2]**2-a[2]**2
            if abs(d)<1e-12:continue
            f2=(u@u-v@v)/d
            if not (.42*max(w,h))**2<f2<(6*max(w,h))**2:continue
            K=np.array([[math.sqrt(f2),0,mid[0]],[0,math.sqrt(f2),mid[1]],[0,0,1.]])
            B=np.linalg.solve(K,H);B/=np.linalg.norm(B[:,0])
            e,g=B[:,0],B[:,1]
            if abs(e@g)>.033:continue
            C=np.linalg.solve(np.column_stack([e,g,-np.cross(e,g)]),-B[:,2])
            if abs(C[0])<8 and 25<C[1]<65 and 3.8<C[2]<23:centres.append(C)
        except np.linalg.LinAlgError:continue
    if len(centres)<4:return None
    centre=np.median(centres,axis=0)
    if np.max(np.percentile(np.abs(centres-centre),80,axis=0)/[.55,.85,.45])>1:return None
    return centre

def _fit(t,xy,C,a,b,duration,cd):
    # Analytic solution in the vertical flight plane with quadratic horizontal drag.
    drag=.5*1.2*math.pi*.033**2/.0577
    beta=drag*cd
    lift=drag*.033*.60*math.pi/30
    D=math.dist(a,b)
    A=math.expm1(beta*D)/duration
    s=np.append(t,1.)*duration
    i0=np.log1p(A*s)/A
    i1=(s-i0)/A
    i2=(s*s/2-i1)/A
    f=i0/i0[-1]
    g=9.81*(i1+A/2*i2)
    base=.033*f+g[-1]*f-g
    top=lift*A/beta*(i1[-1]*f-i1)*1000
    # Infer height by intersecting each measured ray with its estimated depth.
    p=a+f[:-1,None]*(b-a)
    z=(xy[:,1]-p[:,1])*C[2]/(xy[:,1]-C[1])
    x=xy[:,0]+(C[0]-xy[:,0])*z/C[2]
    X=np.column_stack([1-f[:-1],top[:-1]])
    Y=z-base[:-1]
    w=np.ones(len(t))
    for _ in range(4):
        c=np.linalg.lstsq(X*w[:,None],Y*w,rcond=None)[0]
        err=np.abs(Y-X@c)
        w=1/np.sqrt(1+(err/.095)**2)
    return (c[1]*1000,c[0],np.percentile(err,80),np.percentile(np.abs(p[:,0]-x),80))

def estimate(r,et,balls,chart,fps,camera,scale=1.,ticks=None):
    manual=provided(et)
    if manual:return manual
    def skip(reason):return dict(rpm=None,rpmSource=reason,rpmMode='unavailable')
    if et.get('rpmReason'):return skip(str(et['rpmReason']))
    if camera is None:return skip('缺少稳定的相机标定，无法从弧线反推转速。')
    if not r['end'] or r['net'] or not r['model']:return skip('缺少连续的触球至首跳轨迹。')
    if r['type'] not in ('正手','反手','削球'):return skip('该动作不适用底线球转速模型。')
    h=r['h'];b=r['b']
    time=lambda i:((ticks[i]-ticks[h]) if ticks else (i-h)*scale)/fps
    T=time(b)
    if fps<29 or not .48<=T<=1.25:return skip('可用帧数或飞行时间不适合反推转速。')
    def world(p):
        x,y=p
        return np.array([-x,23.77-y] if r['side'] else [x,y],float)
    start=world(r['model']['start']);end=world(r['end'])
    if not 13.5<abs(start[1]-end[1])<30:return skip('球路纵深不足或起止点不稳定。')
    C=np.asarray(camera,dtype=float)
    if C.shape!=(3,) or not np.isfinite(C).all() or not 2.5<C[2]<30 or C[1]<24:
        return skip('机位超出标定范围。')
    obs=[]
    for i in range(h+1,b):
        q=balls.get(i)
        if not q or q[2]:continue
        plane=court_at(chart,i,fps)
        if not plane or plane[5]<.74:continue
        ray=plane[0]@[q[0],q[1],1.]
        if abs(ray[2])<1e-8:continue
        u,v=ray[:2]/ray[2]
        if abs(v*23.77-C[1])>1:obs.append([time(i)/T,(u-.5)*8.23,v*23.77])
    if len(obs)<max(15,.64*(b-h-1)) or np.max(np.diff([0]+[p[0]for p in obs]+[1]))>.205:
        return skip('球心可见帧不足，中间补线不参与转速估计。')
    raw=np.array(obs);t=raw[:,0];xy=raw[:,1:]
    try:
        rpm,z,err,side=_fit(t,xy,C,start,end,T,.55)
        if not (.20<=z<=2.35 and err<.16 and side<.43 and 350<abs(rpm)<5000):
            return skip('画面与连续飞行模型偏差较大，保留动作判断。')
        # Sensitivity checks on drag, height, depth, frame timing and playback time base.
        trials=[rpm]
        for sign in [-1,1]:
            for cd,dz,ds,db,dt,slow in [
                (.55+sign*.075,0,0,0,0,1),(.55,sign*.04,0,0,0,1),
                (.55,0,sign*.38,0,0,1),(.55,0,0,sign*.25,0,1),
                (.55,0,0,0,sign*.65,1),(.55,0,0,0,0,1+sign*(.025 if ticks else .05))]:
                result=_fit(t*T/(T+dt/fps),xy,C*[1,1,1+dz],start+[0,ds],end+[0,db],(T+dt/fps)*slow,cd)
                trials.append(result[0])
    except (ValueError,np.linalg.LinAlgError,FloatingPointError):
        return skip('轨迹拟合不稳定。')
    if not all(np.isfinite(trials)) or min(trials)*max(trials)<=0:
        return skip('标定或计时的微小变化会改变旋转方向。')
    label='上旋' if rpm>0 else '下旋'
    if ('上旋' in r['spin'] or '下旋' in r['spin']) and label not in r['spin']:
        return skip('挥拍与飞行弧线线索不一致。')
    values=np.abs(trials)
    lower=math.floor((min(values)*.8-250)/250)*250
    upper=math.ceil((max(values)*1.25+250)/250)*250
    if lower<250 or upper>6500 or upper-lower>4200:
        return skip('区间过宽，无法给出有用的转速估计。')
    return dict(rpm=[lower,upper],rpmMode='model',rpmComponent=label,
                rpmSource=f'{len(obs)} 帧球心与场线标定拟合的{label}分量，区间仅供比较。')


"""Knee angle, wrist cues and conservative conditional coaching."""
import numpy as np,math
from statistics import median
from insights import meanpt

def at(points,j):return points[j] if points and len(points)>j else None

def joint_angle(joints):
    if not joints:return None
    best=[]
    for side,name in ((0,'左膝'),(1,'右膝')):
        a,b,c=[at(joints,k+side) for k in [6,8,10]]
        if not all([a,b,c]):continue
        u=np.subtract(a,b);v=np.subtract(c,b)
        l=np.linalg.norm(u);r=np.linalg.norm(v)
        if min(l,r)<9 or max(l,r)>2.25*min(l,r):continue
        theta=math.degrees(math.acos(float(np.clip(u@v/(l*r),-1,1))))
        if theta>53:best.append((round(theta),name))
    if not best:return None
    angle,name=min(best)
    return [name,int(angle)]

def wrist_cue(poses,feet,t,side,f,left,stroke,reason,sparse):
    info=dict(spin='证据不足',basis='手腕或拍面被遮挡',wrist=None,move='未判明',rise=None)
    if reason=='soft':info['basis']='疑似轻触，不判断旋转';return info
    if sparse:
        info['basis']='快速采样不足以判读拍面'
    # For a two-handed stroke use the other wrist only if the nominal one is completely hidden.
    tests=[]
    for wid in ([4,5] if left else [5,4]):
        pts=[]
        for i in range(t-max(2,round(f*.093)),t+max(2,round(f*.093))+1):
            p=poses.get(i,[[],[]])[side]
            wrist=at(p,wid)
            if not wrist:continue
            center=meanpt(p[0:2]);hip=meanpt(p[6:8])
            if not center or not hip:continue
            trunk=math.dist(center,hip)
            if trunk<11:continue
            pts.append((i,np.asarray(wrist,dtype=float),np.asarray(center,dtype=float),trunk))
        if len(pts)<3 or pts[0][0]>=t or pts[-1][0]<=t:continue
        tests.append((pts,wid))
        if stroke!='反手' or len(pts)>=4:break
    if not tests:return info
    pts,wid=max(tests,key=lambda q:len(q[0]))
    scale=feet[3] if feet else None
    trunk=median(p[3] for p in pts)
    if max(p[3] for p in pts)>1.6*min(p[3] for p in pts):return info
    start,end=pts[0][0],pts[-1][0]
    center=min(pts,key=lambda p:abs(p[0]-t))
    if abs(center[0]-t)>.045*f:return info
    rel=[(i,pt-ref) for i,pt,ref,_ in pts]
    a,b=rel[0][1],rel[-1][1];c=center[1]-center[2]
    duration=(end-start)/f
    if duration<.055:return info
    path=sum(float(np.linalg.norm(a[1]-b[1])) for a,b in zip(rel,rel[1:]))
    dy=float(a[1]-b[1]);before=float(a[1]-c[1]);after=float(c[1]-b[1])
    dz=dy/trunk
    if scale and .21<trunk/scale<1.13:
        v=3.6*path/scale/duration
        if 1.0<=v<=62 and path>.08*trunk:info['wrist']=round(v,1)
    info['move']='上提' if dz>.20 else '下切' if dz<-.20 else '横向或变化小'
    info['rise']=round(dz,2)
    info['basis']='手腕变化较小，拍面方向不清'
    if sparse or len(pts)<4 or stroke in ('待确认','发球','高压') or path/trunk>2.65:
        info['basis']='快速模式仅供定位，标准模式可细看挥拍' if sparse else '此拍缺少可靠的连续挥拍线索'
        return info
    if c[1]<-.28*trunk or min(abs(center[1][0]-0),abs(center[1][0]-1280))<7:
        info['basis']='高位或出画，拍面方向不清';return info
    if abs(dy)<.38*path or abs(dz)<.33:return info
    if math.copysign(1,dy)*min(before,after)>.044*trunk and dy>0 and min(before,after)>.074*trunk:
        info.update(spin='上旋倾向',basis='触球前后持拍腕相对肩部持续上提')
    elif dy<0 and max(before,after)<-.074*trunk:
        info.update(spin='下旋倾向',basis='触球前后持拍腕相对肩部持续下行')
    else:info['basis']='触球前后方向有变化，不能只看收拍'
    return info

def advice(e,q,land,player,ball,foot):
    side=e['side'];s=e['stroke'];run=e['speeds'][side*2]
    if e.get('reason')=='soft':return '疑似轻挡或喂球，先核对是否属于本回合。'
    if not player:return '触球时身体出画。下次把镜头后移，留出两侧跑动空间。'
    center=meanpt(player[:2]);hip=meanpt(player[6:8]);trunk=math.dist(center,hip) if center and hip else 0
    if s=='发球':return '抛球后保持伸展，落地先稳住重心，再接第一拍。'
    if ball and trunk>11 and center and hip:
        if ball[1]<center[1]-.18*trunk:return '来球偏高。提早侧身，主动让出空间，避免只伸手够球。'
        if ball[1]>hip[1]+.38*trunk:return '触球较低。先用腿降重心，保持躯干稳定，再向前上方送拍。'
        if abs(ball[0]-hip[0])>1.96*trunk:return '触球离身体较远。先用小步靠近，击球后用外侧腿蹬地回位。'
    if run is not None and run>=13:return '这拍移动较快。到位前用小步制动，再转髋挥拍，留出回位时间。'
    if land:
        u,v=land['uv'];depth=(v if not side else 1-v)*23.77
        if min(u,1-u)<.10:return '首跳靠近边线。下次保留横向余量，用深度调动对手。'
        if depth<0:return '首跳估计靠近底线外侧。先复核落点，再试着增加向上摩擦。'
        if depth<1.9:return '这拍打得较深。挥完先回到对方可回球角度的中间。'
        if depth>5.5:return '落点偏短。若目标是压深，触球后把拍头多向前送一段。'
    if q.get('spin')=='上旋倾向':return '挥拍有明显上提。保持向上摩擦，同时向目标方向伸展。'
    if q.get('spin')=='下旋倾向':return '拍子有下行趋势。削球时先稳住拍面，再向目标方向送出。'
    if s=='反手':return '对手触球时先做分腿垫步，转肩引拍，把触球点留在身前。'
    if s=='正手':return '引拍时先转肩，触球后让身体带动收拍，再回到准备姿势。'
    return '这一拍触球被遮挡。慢放核对触球点和回位脚步。'


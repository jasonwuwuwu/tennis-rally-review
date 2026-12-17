"""Convert detections into a local browser session and a renderer-ready draft."""
from pathlib import Path
import csv,io,math,re,json,struct,datetime,os
import numpy as np
from auto_events import analyze,ground

def movie_metadata(source):
    # Creation time and leading empty edits from a local MP4/MOV. Do not copy location metadata.
    result={'date':'','origin':0.}
    with source.open('rb') as fp:
        def atoms(lo,hi):
            while lo+8<=hi:
                fp.seek(lo);buf=fp.read(16)
                n,name=struct.unpack('>I4s',buf[:8])
                hdr=8
                if n==1:n=struct.unpack('>Q',buf[8:16])[0];hdr=16
                if n<hdr or lo+n>hi:break
                yield name,(lo+hdr,lo+n)
                lo+=n
        def first(block,name):
            return next((b for k,b in atoms(*block) if k==name),(0,0))
        def head(block):
            fp.seek(block[0]);return fp.read(min(block[1]-block[0],64))
        try:
            moov=first((0,source.stat().st_size),b'moov')
            q=head(first(moov,b'mvhd'))
            if not q:return result
            width=8 if q[0]==1 else 4
            date=int.from_bytes(q[4:4+width],'big');scale=int.from_bytes(q[4+2*width:8+2*width],'big')
            if 3029529600<date<4700000000:
                dt=datetime.datetime.fromtimestamp(date-2082844800,datetime.timezone.utc).astimezone()
                result['date']=dt.strftime('%Y/%m/%d')
            for k,track in atoms(*moov):
                if k!=b'trak':continue
                info=head(first(first(track,b'mdia'),b'hdlr'))
                if info[8:12]!=b'vide':continue
                edit=head(first(first(track,b'edts'),b'elst'))
                if len(edit)<16 or not scale:continue
                size=8 if edit[0]==1 else 4
                duration=int.from_bytes(edit[8:8+size],'big')
                index=int.from_bytes(edit[8+size:8+2*size],'big',signed=True)
                if index==-1 and duration/scale<5:result['origin']=duration/scale
                break
        except (ValueError,OverflowError,OSError,IndexError,struct.error):pass
    return result

def names(path,defaults=None):
    meta=movie_metadata(path);s=path.stem.strip()
    m=re.search(r'(?<!\d)(?:(19\d\d|20\d\d)[年_ .-]?)?(0?[1-9]|1[012])(?:月|[._ -])(0?[1-9]|[12]\d|3[01])日?(?!\d)',s)
    if m:
        try:
            dt=datetime.date(int(m[1] or 2000),int(m[2]),int(m[3]))
            meta['date']=dt.strftime('%Y/%m/%d' if m[1] else '%m/%d')
            s=s[:m.start()]+' '+s[m.end():]
        except ValueError:pass
    a,b='球员 A','球员 B'
    m=re.search(r'(?:^|[\s_·,，-])([^\s_·,，-]{1,18}?)\s*(?:vs\.?|对阵|对战|对)\s*([^\s_·,，-]{1,18})(?=$|[\s_·,，-])',s,re.I)
    if m:
        a,b=m[1],m[2];s=s[:m.start()]+' '+s[m.end():]
    s=re.sub(r'(?i)(?:^|[ _-])(?:\d{6,}|1080p|720p|[248]k|raw|\d+fps)(?=$|[ _-])',' ',s)
    s=re.sub(r'[_·\s,-]+',' ',s).strip()
    generic=not 1<len(s)<=40 or re.match(r'(?i)(?:img|vid|wx|mmexport|mov|dsc|clip|p?xl|gopr|dji|screen|wechat|video|trim|short|mp4|mvimg)\b|^[0-9a-f]{10,}$|^[\d ._-]+$',s)
    meta.update(title='网球友谊赛' if generic else s,p0=a,p1=b)
    for key,value in (defaults or {}).items():
        if key in ('title','date','p0','p1') and value:meta[key]=str(value).strip()[:40 if key=='title' else 22]
    return meta

def foot(C,P,t,side,f):
    coords=[]
    for j in range(max(0,t-round(.106*f)),min(len(P),t+round(.106*f)+1),max(1,round(.045*f))):
        p=P[j][side]
        if not p or not C[j] or C[j][1]<.66:continue
        x,y,b,h,pts=p
        # Use the box bottom and ankle centre for ground location, never the airborne ball height.
        ankles=[q for q in pts[10:12] if q]
        if ankles:
            y=min(y+.04*h,max(y-.07*h,max(q[1] for q in ankles)+.042*h))
            if len(ankles)==2:x=.7*x+.15*(ankles[0][0]+ankles[1][0])
        uv=ground(C[j],x,y)
        if uv and -.5<uv[0]<1.5 and -.5<uv[1]<1.5 and ((uv[1]>.35) if side==0 else (uv[1]<.65)):coords.append(uv)
    return np.median(coords,axis=0) if len(coords)>=2 else None

def metric(a,b):
    return float(np.linalg.norm((np.array(a)-b)*[8.23,23.77]))

def run_speed(C,P,t,side,f):
    lo=max(0,t-round(.41*f));hi=min(len(P)-1,t+round(.10*f))
    if (hi-lo)/f<.27:return None
    a=foot(C,P,lo,side,f);b=foot(C,P,hi,side,f)
    if a is None or b is None:return None
    v=3.6*metric(a,b)*f/(hi-lo)
    if not 0<=v<37:return None
    return round(v,1)

def describe(e,X,F,C,P,f,size,angle,lefties):
    t=e['frame'];side=e['side'];land=e['bounce'];p=P[t][side]
    stroke='待确认';speed=None;hand=0;sd=[None,None,None]
    close=next((j for d in range(0,round(.08*f)+1) for j in (t-d,t+d) if 0<=j<len(F) and F[j]==2),None)
    if p and close is not None and e['evidence'] not in ('sound','soft'):
        x,y=X[close];u,z,w,h,pts=p
        if z-y>1.16*h and abs(x-u)<.65*h and t<1.8*f:stroke='发球'
        elif .13*h<abs(x-u)<1.52*h:
            hand=1 if (x-u)*(1-2*side)>0 else -1
            stroke='正手' if (hand>0) != (side in lefties) else '反手'
    if stroke=='待确认' and p and side==0 and e['evidence']!='soft' and p[4] and .08*size[0]<p[0]<.92*size[0]:
        # Only use a wrist when its lateral extension is clear and there is a body reference.
        wrists=p[4][4:6]
        center=[j[0] for j in p[4][6:8] if j]
        if center and len(wrists)==2:
            dominant=wrists[0 if side in lefties else 1]
            if dominant:
                delta=(dominant[0]-.5*(p[0]+float(np.mean(center))))/p[3]
                if abs(delta)>.17 or (abs(delta)>.11 and all(wrists) and abs(wrists[0][0]-wrists[1][0])<.15*p[3]):
                    hand=1 if delta>0 else -1
                    stroke='正手' if (hand>0)!=(side in lefties) else '反手'
    if angle=='high' and C[t] and C[t][1]>.67 and e['evidence'] not in ('sound','soft'):
        sd=[run_speed(C,P,t,0,f),None,run_speed(C,P,t,1,f)]
        if p and land and (land['frame']-t)/f>.31 and C[land['frame']][1]>.66:
            loc=foot(C,P,t,side,f)
            if loc is not None and p[1]<size[1]*1.03:
                if close is not None:
                    # Lateral only, intersect the player's ground row for a strike-depth proxy.
                    ground_proxy=ground(C[t],X[close,0],p[1])
                    if ground_proxy and abs(ground_proxy[0]-loc[0])<.37:loc[0]=ground_proxy[0]
                v=metric(loc,land['uv'])*3.6*f/(land['frame']-t)
                if 16<v<242:sd[1]=round(v)
    trial=e['evidence']=='soft'
    if trial:note='可能是轻触或喂球，未计入正式拍次。'
    elif e['evidence']=='sound':note='主要由声音定位，建议慢放查看拍面和球。'
    elif land:
        u,v=land['uv'];depth=(v if not side else 1-v)*11.885*2
        if u<0 or u>1 or depth<0:note='落点靠近界线，回看第一跳再判断。'
        elif depth<1.6:note='这拍压得较深，留意击球后的回位。'
        elif min(1-u,u)<.15:note='落点接近边线，练习时可以多留一点余量。'
        elif depth>5.49:note='落点在发球区内，回看这拍是否有意放短。' if stroke!='发球' else '观察发球落点和下一拍的准备位置。'
        else:note='落在发球线与底线之间，留意下一拍的准备。'
    elif e['evidence']=='gap':note='触球前后有遮挡，建议慢放核对击球时刻。'
    else:note='首跳不够清晰，先回看挥拍和击球位置。'
    return stroke,sd,note,hand

def contact_joints(P,hits,info,progress):
    """Re-evaluate player crops around impacts without a second video decode."""
    store=info.pop('focus_cache',None)
    if not store:return 0
    work={};f=info['fps'];near=max(1,round(f*.035))
    for event in hits:
        i=event['frame'];side=event['side']
        for q in (i-near,i,i+near):
            t=round(q/store.scale)*store.scale
            if 0<=t<len(P) and P[t][side]:work[t]=side
    count=0
    for k,(i,side) in enumerate(sorted(work.items())):
        if k%10==0:progress(92+round(3*k/max(1,len(work))),'正在细化触球附近的手腕和关节')
        p=P[i][side]
        pts=store.joints(i,side,info['size'][::-1])
        if not pts:continue
        p[4]=pts;count+=1
        for dt in (-1,1):
            j=i+dt
            if 0<=j<len(P) and j not in work and P[j][side] and P[j][side][4] and max(i,j) not in info['cuts']:
                prev=P[j][side][4]
                P[j][side][4]=[[round((a[0]+b[0])*.5),round((a[1]+b[1])*.5)] if a and b else a or b for a,b in zip(prev,pts)]
    return count

def roundup(path,data,audio,defaults=None,lefties=(),focus=None):
    meta=names(path,defaults);origin=meta['origin']
    angle,C,P,X,F,H=analyze(data,audio)
    refined=contact_joints(P,H,data,focus) if focus else 0
    n=len(C);f=float(data['fps']);w,h=data['size'];W,H0=data['origin']
    m=min(1280/w,720/h);dx=(1280-w*m)*.5;dy=(720-h*m)*.5
    def tm(t):return round(float(t)/f+origin,6)
    def px(x,y):return [round(float(dx+x*m),2),round(float(dy+y*m),2)]
    def src(x,y):return [round(float(x)*W/w,1),round(float(y)*H0/h,1)]
    points=[];events=[];shots=[];raw=[];pose={};poseB={};courts=[];bones=[];extra=0
    for i in range(n):
        if F[i]:
            x,y=px(*X[i]);points.append(dict(kind='ball',x=x,y=y,t=tm(i),auto=True,inferred=bool(F[i]==1)))
            raw.append([i,*src(*X[i])])
        pq=[]
        for k in (0,1):
            p=P[i][k];joints=p[4] if p and p[4] else []
            if joints and sum(1 for q in joints if q)>=5:
                (poseB if k else pose)[str(i)]=[src(*a) if a else None for a in joints]
                pq.append([px(*a) if a else None for a in joints])
            else:pq.append([])
        if any(pq):bones.append([i,*pq])
        if C[i] and (i%max(1,round(f*.11))==0 or i in data['cuts'] or i==n-1):
            outside=any(x<0 or x>w-1 or y<0 or y>h-1 for x,y in C[i][2])
            extra+=int(outside)
            courts.append([i,[px(x,y) for x,y in C[i][2]],round(C[i][1],2),bool(outside)])
    for k,e in enumerate(H):
        t=e['frame'];side=e['side'];land=e['bounce'];ev=e['evidence']
        stroke,speeds,note,hand=describe(e,X,F,C,P,f,(w,h),angle,lefties)
        included=ev!='soft'
        check=ev in ('soft','sound') or stroke=='待确认' or (ev=='gap' and not F[t]) or (ev=='edge' and e['score']<2.25) or angle=='unknown'
        if ev=='soft':land=None
        evt=dict(id=k+1,t=tm(t),side=side,stroke=stroke,note=note,ok=included,auto=True,check=check,reason=ev,speeds=speeds,hand=hand)
        shot=dict(frame=t,side=side,stroke=stroke,note=note,speeds=speeds,automatic=True,evidence=ev,check=check)
        if land:
            x,y=px(*land['pixel']);u,v=land['uv'];j=land['frame']
            points.append(dict(kind='land',x=x,y=y,t=tm(j),auto=True,inferred=not land['observed'],event=k+1,uv=[u,v]))
            shot['bounce']=[j,u,v]
        if included:shots.append(shot)
        events.append(evt)
    details=dict(algorithm=2,angle=angle,origin=origin,frames=n,observations=int((F==2).sum()),interpolated=int((F==1).sum()),
                 bones=bones,courts=courts,extrapolated=extra>0,audio=bool(audio),lefties=list(lefties),sampling=round(float(data.get('step',.145)),3),
                 cuts=data['cuts'],poseFrames=[len(pose),len(poseB)],courtFrames=sum(c is not None for c in C),refined=refined)
    tags=dict(format=1,date=meta['date'],video=path.name,bytes=path.stat().st_size,duration=tm(n),events=events,points=points,
              fields=[meta['title'],meta['p0'],meta['p1'],'0',str(tm(n)),str(round(f,5))],analysis=details)
    review=dict(title=meta['title'],event='TENNIS',round='自动初稿',date=meta['date'],players=[meta['p0'],meta['p1']],score='自动初稿 · 单机位估算',
                source='低机位 · 近端优先' if angle=='low' else '跑速与首跳前水平球速为估算',credit=meta['title'],
                size=[W,H0],fps=f,first=0,last=n-1,shots=shots,ball=raw,pose=pose,pose_far=poseB,replays=[],
                automatic=True,interp=[int(i) for i in np.flatnonzero(F==1)],cuts=data['cuts'])
    return tags,review

def encode(content):
    return json.dumps(content,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def table(tags):
    fp=io.StringIO(newline='')
    out=csv.writer(fp)
    kind="横移" if tags["analysis"]["angle"]=="low" else "跑速"
    out.writerow(['序号','时间(秒)','画面位置','动作推测','状态','依据','首跳时间(秒)','横向比例','距远端底线比例',f'A {kind}估计(km/h)','水平球速估计(km/h)',f'B {kind}估计(km/h)','提示'])
    count=0
    for e in tags['events']:
        land=next((p for p in tags['points'] if p.get('event')==e['id'] and p['kind']=='land'),None)
        count+=int(e['ok'])
        basis={'gap':'遮挡前后推断','turn':'球路转折','edge':'单侧球路','sound':'声音为主','soft':'疑似轻触'}
        out.writerow([count if e['ok'] else '',round(e['t'],3),'远端 B' if e['side'] else '近端 A',e['stroke'],'未计入' if not e['ok'] else '建议回看' if e['check'] else '初稿',
                      basis.get(e['reason'],''),round(land['t'],3) if land else '',*(land['uv'] if land else ['','']),*e['speeds'],e['note']])
    return fp.getvalue()


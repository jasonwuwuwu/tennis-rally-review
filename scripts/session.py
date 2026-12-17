"""A single, content-independent report schema for the compact and professional views."""
from pathlib import Path
from statistics import median
import json, math, base64, html, re, sys, csv, io
import cv2 as cv
import numpy as np
from insights import ground_chart, court_at, ground_body, body_position, meanpt, locate
from cues import joint_angle, wrist_cue, advice

ASSETS=Path(__file__).resolve().parents[1]/'assets'
def safejson(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')

def cropper(pose,ball,extra,extent):
    x,y,w,h=extent
    pts=[p for p in (pose or []) if p]
    if not pts and not ball:return [x,y,w,h]
    center=meanpt(pts[:8]) or ball
    if ball and (not pts or abs(ball[0]-center[0])<.60*w):
        center=[a*.57+b*.43 for a,b in zip(center,ball)]
    used=pts[:8]+([ball] if ball else [])+[p[1:3]for p in extra]
    spread=max([abs(q[0]-center[0]) for q in used]+[20])
    height=max([abs(q[1]-center[1]) for q in used]+[22])
    cw=min(w,h*1.3,max(115.,spread*2.45,height*2.85))
    ch=cw/1.3
    return [round(max(x,min(x+w-cw,center[0]-cw/2)),2),round(max(y,min(y+h-ch,center[1]-ch/2)),2),round(cw,2),round(ch,2)]

def flight(origin,landing,seconds,launch):
    """A time-parametrized reference curve through two grounded points; no metric result without anchors."""
    if not origin or not landing or not .28<=seconds<=2.1:return None
    x,y=origin;u,w=landing
    if not 12.0<y<31.5 or w>=11.885 or w<-4.5 or abs(x)>10 or abs(u)>9:return None
    k=(y-11.885)/(y-w)
    if not .05<=k<=.95:return None
    if not launch:return dict(start=origin,end=landing,cross=k)
    # Gravity-only side view. Never infer RPM or use the image-space height in the ground homography.
    c=.5*9.81*seconds**2
    p=max(0,min(1,(c+.033-launch)/(2*c)))
    top=lambda z:launch*(1-z)+.033*z+c*z*(1-z)
    net=.914+min(1,abs(x+(u-x)*k)/5.485)*.156
    gap=top(k)-net-.033
    if gap<-.06:return dict(start=origin,end=landing,cross=k)
    return dict(start=origin,end=landing,cross=k,z0=launch,curve=c,peak=round(top(p),1),gap=round(max(0,gap),1),net=round(net,3))

def frame_info(tags,corrections=None):
    from broadcast import enrich,reviewed_rally,reference_edits
    v=tags['analysis'];fps=float(tags['fields'][5]);offset=float(v.get('origin',0))
    ref=reviewed_rally() if v.get('reviewedPublicRally') and not corrections and 854<=v['frames']<=856 and abs(fps-60)<.01 else None
    if ref:corrections=reference_edits(ref)
    ts=lambda z:round((z-offset)*fps)
    w,h=v['sourceSize'];scale=min(1280/w,720/h);width,height=w*scale,h*scale
    extent=[(1280-width)/2,(720-height)/2,width,height]
    chart=ground_chart(v['courts']);poses={i:(a,b) for i,a,b in v['bones']}
    feet=[{},{}]
    for i,players in poses.items():
        pl=court_at(chart,i,fps)
        for side,p in enumerate(players):
            pt=ground_body(p,pl,side)
            if pt:feet[side][i]=pt
    balls={ts(p['t']):[p['x'],p['y'],int(p.get('inferred',False))] for p in tags['points'] if p['kind']=='ball'}
    heads=[[ts(p['t']),p['x'],p['y']]for p in tags['points'] if p['kind']=='head']
    lands={p['event']:p for p in tags['points'] if p.get('event') and p['kind']=='land' and p.get('uv') is not None}
    edits=corrections or {}
    scale=float(edits.get('timeScale',1.));ticks=edits.get('timeTicks')
    if not .1<=scale<=10:raise ValueError('时间校正比例无效。')
    if ticks is not None and (len(ticks)!=v['frames'] or not all(math.isfinite(z) for z in ticks) or any(b<=a for a,b in zip(ticks,ticks[1:]))):raise ValueError('各帧时间标定必须严格递增且长度与原片一致。')
    if edits.get('unit','px/s') not in ('km/h','px/s'):raise ValueError('未知拍速单位')
    if 'frames' in edits and int(edits['frames'])!=v['frames']:raise ValueError('校对记录帧数与视频不符')
    tactical=[dict(m) for m in feet]
    for t,side,x,y in edits.get('positions',[]):
        if side not in (0,1) or not isinstance(t,int) or not 0<=t<v['frames'] or not (-10<x<10 and -12<y<36):
            raise ValueError('手工站位应提供帧号、球员及有效场地坐标。')
        tactical[side][t]=(.5+x/8.23,y/23.77)
    picks=edits.get('shots',[])
    events=[e for e in tags['events'] if e['ok']]
    if picks:
        assigned=set();pairs=[]
        for et in picks:
            h=int(et['frame']);side=int(et.get('side',0))
            for field in ('rate','speed','peak','gap','launch','top','cross'):
                if et.get(field) is not None and (not isinstance(et[field],(float,int)) or not math.isfinite(et[field])):raise ValueError('校对数值无效 '+field)
            if et.get('type') and et['type'] not in ('正手','反手','高压','发球','截击','画外','待确认','挑高','削球','其他'):raise ValueError('未知动作类型')
            if not isinstance(et.get('racket',[]),list):raise ValueError('拍头记录必须按原片帧号排列')
            if len(et.get('racket',[]))>0 and edits.get('unit')=='km/h' and 'rate' not in et:raise ValueError('使用 km/h 需提供校准过的拍头速度。')
            if not 0<=h<v['frames'] or side not in (0,1):raise ValueError('校对记录中的击球帧或球员位置无效')
            near=min((e for e in events if e['side']==side and e['id'] not in assigned),key=lambda e:abs(ts(e['t'])-h),default=None)
            if not near or abs(ts(near['t'])-h)>.17*fps:
                near=dict(t=h/fps+offset,side=side,stroke='待确认',speeds=[None]*3,id=-h-1,reason='edited',ok=True)
            assigned.add(near['id']);pairs.append((h,near,et))
        if not edits.get('only'):pairs.extend((ts(e['t']),e,{})for e in events if e['id'] not in assigned)
        pairs.sort(key=lambda p:p[0])
    else:pairs=[(ts(e['t']),e,{})for e in events]
    from spin import camera_from_plane,estimate
    camera=edits.get('camera')
    if camera is None and v['angle']!='low':camera=camera_from_plane(chart,extent)
    shots=[]
    for j,(h,e,et) in enumerate(pairs):
        side=e['side'];kind=et.get('type',e['stroke']);k={'正手':0,'反手':1}.get(kind,2)
        land=lands.get(e['id']);end=None;ls=None
        if land:
            ls=ts(land['t']);u,vv=land['uv']
            end=[round((u-.5)*8.23*(1-2*side),3),round((1-vv if side else vv)*23.77,3)]
        if 'landing' in et:
            land=None;ls=None;end=None
            if et.get('landing') and (len(et['landing'])!=3 or not all(isinstance(q,(int,float))and math.isfinite(q)for q in et['landing'])):raise ValueError('落点必须包含帧号和场地坐标。')
            if et['landing']:ls,*end=et['landing']
        first=max(0,h-round(fps*.48),max([c for c in v['cuts'] if c<=h] or [0]))
        next_t=min(v['frames'],pairs[j+1][0] if j+1<len(pairs) else v['frames'],min([c for c in v['cuts'] if c>h] or [v['frames']]))
        if ls is not None and not h<ls<next_t:end=ls=None
        last=max(h,min(next_t-1,ls if ls else h+round(fps*1.06)))
        aerial=et.get('airEnd') if not end else None
        if aerial is not None:
            if not h<int(aerial)<next_t or not et.get('world'):raise ValueError('空中截断需给出触球后、下一拍之前的帧与球路。')
            last=int(aerial)
        if et.get('viewUntil') and not end:last=max(last,min(int(et['viewUntil']),next_t-1))
        for row in et.get('pixels',[]):balls[int(row[0])]=[row[1],row[2],int(row[3]) if len(row)>3 else 0]
        for t,pts in et.get('poses',{}).items():
            i=int(t);players=list(poses.get(i,([],[])));players[side]=pts;poses[i]=players
        player=poses.get(h,([],[]))[side]
        foot=body_position(feet[side],h,max(2,round(.15*fps))) or body_position(feet[side],h,max(3,round(.29*fps)))
        close=next((balls[q][:2]for m in range(round(.053*fps)+1)for q in (h-m,h+m) if q in balls and not balls[q][2]),None)
        if e.get('reason') in ('sound','soft') and not et.get('pixels'):close=None
        origin=launch=None
        if foot and foot[2] is not None:
            u,vv,fy,ppm=foot
            if close:
                bp=locate(court_at(chart,h,fps),close[0],fy)
                if bp and abs(bp[0]-u)<.37:u=bp[0]
            origin=[round((u-.5)*8.23*(1-2*side),2),round((1-vv if side else vv)*23.77-.36,2)]
            hand=next((p for p in player[4:6] if p),None) if player else None
            point_ref=close or hand
            if point_ref:
                z=(fy-point_ref[1])/ppm
                if .16<z<3.5:launch=round(z,2)
        if et.get('start'):origin=et['start']
        if et.get('launch'):launch=et['launch']
        dur=((ticks[ls]-ticks[h]) if ticks else (ls-h)*scale)/fps if ls else None
        model=flight(origin,end,dur,launch) if dur else None
        if et.get('world') and (end or aerial):
            model=dict(path=et['world'],start=et['world'][0][:2],end=end or et['world'][-1][:2],cross=et['cross'],peak=et.get('peak'),gap=et.get('gap'),net=et.get('top',.914))
        speed=e['speeds'][1] if end else None
        if 'speed' in et:speed=et['speed']
        if et.get('net') or not end:speed=None
        if et.get('landing') and end and not et.get('net') and 'speed' not in et and speed:
            if model and origin and dur:speed=round(math.dist(origin,end)*3.6/dur)
            elif not land:speed=None
        metrics=et.get('racket',[r for r in heads if abs(h-r[0])<=fps*.25])
        rate=et.get('rate')
        if metrics and 'rate' not in et and len(metrics)>2 and edits.get('unit','px/s')=='px/s':
            delta=(metrics[-1][0]-metrics[0][0])/fps
            if delta>0:rate=round(sum(math.dist(p[1:3],q[1:3])for p,q in zip(metrics,metrics[1:]))/delta)
        cue=wrist_cue(poses,foot if foot and foot[2] is not None else None,h,side,fps,side in v.get('lefties',[]),kind,e.get('reason'),v.get('sampling',0)>.2)
        angle=joint_angle(player);knee=(angle[0]+'约 '+str(angle[1])+'°') if angle else ''
        spin=et.get('spin',cue['spin']);basis=et.get('why',cue['basis'])
        if not et and spin!='证据不足':basis='根据腕部线索推测。'+basis
        hint=advice({**e,'stroke':kind},cue,land,player,close,foot)
        obs=et.get('obs') or ('触球至首跳 %.2f 秒，水平球速约 %d km/h。'%(dur,speed) if speed and dur else '首跳位置不清，请对照触球画面和随挥。' if not end else '已定位首跳，击球站位或场线不够清楚。')
        if e.get('auto') is False and e.get('note'):obs=e['note']
        # A wrist trace is labelled separately. It is never reported as a measured racket head.
        wrist=[]
        if player:
            ids=[4,5] if side in v.get('lefties',[]) else [5,4]
            if kind=='反手' and len(player)>5 and player[4] and player[5]:
                ids.sort(key=lambda z:math.dist(player[z],close) if close else 0)
            for i in range(max(first,h-round(.15*fps)),min(last,h+round(.15*fps))+1):
                ps=poses.get(i,([],[]))[side]
                if len(ps)>ids[0] and ps[ids[0]]:wrist.append([i,*ps[ids[0]][:2]])
        if len(wrist)<3 or wrist[-1][0]-wrist[0][0]>.45*fps:wrist=[]
        result=dict(id=j+1,side=side,a=first,h=h,b=last,k=k,type=kind,hit=round(h/fps+offset,2),end=end,
                     depth=round(end[1],1) if end and not et.get('net') else None,model=model,net=bool(et.get('net')),
                     speed=speed,run=e['speeds'][::2],duration=round(dur,3) if dur else None,
                     rawRate=rate,rate=round(rate) if rate else None,wristSpeed=cue.get('wrist'),spin=spin,why=basis,
                     knee=et.get('knee',knee),obs=obs,tip=et.get('tip',hint),racket=metrics,wrist=wrist,
                     box=cropper(player,close,metrics,extent),missing=e.get('insight',{}).get('ballWhy') or '估算依据不足',
                     reviewed=bool(et),sourceId=e.get('id'),focal=close or meanpt(player[:8] if player else []))
        if et.get('missing'):result['missing']=str(et['missing'])
        if aerial:result['aerial']=True
        if result['wristSpeed'] is not None:result['wristSpeed']=round(result['wristSpeed']/scale,1)
        result.update(estimate(result,et,balls,chart,fps,camera,scale,ticks))
        if result.get('rpmComponent') and result['spin'] in ('证据不足','未判定','难判断'):
            result.update(spin=result['rpmComponent']+'倾向',why='根据飞行弧线推测，未直接观测到球面旋转。')
        shots.append(result)
    selected=next((r for r in shots if r['end'] and r['model'] and r['speed'] and r['model'].get('peak') and (r['racket'] or r['wrist'])),next((r for r in shots if r['speed']),shots[0] if shots else None))
    session=dict(version=3,template='rally-cinema-3',title=tags['fields'][0],players=tags['fields'][1:3],date=tags['date'],fps=fps,origin=offset,frames=v['frames'],cuts=v['cuts'],extent=extent,video=tags['video'],size=v['sourceSize'],angle=v['angle'],shots=shots,
                opening=int(edits.get('opening') or (selected['id'] if selected else 0)),unit=edits.get('unit','px/s'),
                poses=poses,balls=balls,proxy=bool(v.get('proxy')),method=edits.get('method',''),sourceBytes=tags['bytes'])
    session.update(timeScale=scale,timeTicks=ticks)
    return enrich(session,tactical,ref)

def report(dest,session,video,embed=True):
    path=Path(video);layout=(ASSETS/'review.html').read_text('utf8')
    js='\n'.join((ASSETS/n).read_text('utf8') for n in ('heat.js','court.js','display.js','stadium.js','broadcast.js','filmplayer.js','download.js','player.js'))
    css='\n'.join((ASSETS/f).read_text('utf8') for f in ['review.css','cinema.css'])
    session={**session,'embedded':embed,'csv':table(session),'mime':{'.mov':'video/quicktime','.webm':'video/webm'}.get(path.suffix.lower(),'video/mp4')}
    layout=layout.replace('/*SESSION_STYLE*/',css).replace('// SESSION_JS',js)
    p,b=layout.split('<!--VIDEO-->')
    p=p.replace('{{HEADING}}',html.escape(session['title']).replace('{','&#123;')).replace('{{PAYLOAD}}',safejson(session))
    with Path(dest).open('wb') as fp:
        fp.write(p.encode('utf8'))
        if embed:
            with path.open('rb')as f:
                for block in iter(lambda:f.read(786432),b''):
                    fp.write(b'<script type="application/octet-stream" class="mediaPart">'+base64.b64encode(block)+b'</script>\n')
        fp.write(b.encode('utf8'))
def table(session):
    x=io.StringIO(newline='');w=csv.writer(x)
    w.writerow(['拍次','触球时间(s)','球员','动作','球速估计(km/h)','拍头投影速度('+session['unit']+')','腕部相对速度(km/h)','首跳用时(s)','距底线(m)','弧顶估计(m)','过网余量估计(m)','膝角','旋转倾向','推测依据','观察','建议','转速下限(rpm)','转速上限(rpm)','转速依据或缺失原因','A跑速估计(km/h)','B跑速估计(km/h)','球员名称','球速缺失原因'])
    for r in session['shots']:
        m=r['model']or {}
        vals=[r['id'],r['hit'],'AB'[r['side']],r['type'],r['speed'],r['rate'],r['wristSpeed'],r['duration'],r['depth'],m.get('peak'),m.get('gap'),r['knee'],r['spin'],r['why'],r['obs'],r['tip']]
        vals.extend([*(r.get('rpm') or [None,None]),r.get('rpmSource',''),*r['run'],session['players'][r['side']],'' if r['speed'] else r['missing']])
        w.writerow(["'"+z if isinstance(z,str) and z.lstrip().startswith(('=','+','-','@')) else z for z in vals])
    return x.getvalue()


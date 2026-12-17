"""Convert a matching browser tag file to the review format, using video-pixel coordinates."""
from pathlib import Path
import argparse,json
import cv2 as cv,numpy as np
from timing import first_pts
def convert(video,tags,out,corners):
    file=Path(video)
    if Path(out).resolve() in (file.resolve(),Path(tags).resolve()):raise ValueError('Choose a separate review file')
    r=json.loads(Path(tags).read_text('utf-8-sig'))
    v=cv.VideoCapture(str(file));fps=v.get(5);w,h=int(v.get(3)),int(v.get(4));n=int(v.get(7));v.release()
    if r.get('format')!=1 or file.stat().st_size!=r['bytes'] or not fps or abs(n/fps-r['duration'])>.25:raise ValueError('Use the original video matching the tag file')
    title,p0,p1,a,b,_=r['fields']
    title=title.strip() or '网球友谊赛'
    p0=p0.strip() or '球员 A'
    p1=p1.strip() or '球员 B'
    auto=r.get('analysis') or {}
    origin=float(auto['origin']) if 'origin' in auto else first_pts(video)
    def index(seconds):return max(0,round((float(seconds)-origin)*fps))
    start=index(a);end=min(n-1,index(b)-1)
    events=sorted([e for e in r['events'] if e['ok'] and start<=index(e['t'])<=end],key=lambda e:e['t'])
    if not events:raise ValueError('Confirm at least one stroke inside the export time range')
    m=min(1280/w,720/h);off=np.array([(1280-w*m)*.5,(720-h*m)*.5])
    track={'ball':{},'land':{},'head':{}}
    projected={};interpolated=set()
    for p in sorted(r['points'],key=lambda z:(not z.get('auto',False),z['t'])):
        f=index(p['t'])
        if f<start or f>end or p['kind'] not in track:continue
        x,y=(np.array([p['x'],p['y']])-off)/m
        if 0<=x<w and 0<=y<h:
            track[p['kind']][f]=[round(x,1),round(y,1)]
            if p['kind']=='land' and p.get('uv') and len(p['uv'])==2 and all(-.5<=a<=1.5 for a in p['uv']):projected[f]=p['uv']
            if p['kind']=='ball':
                if p.get('inferred'):interpolated.add(f)
                else:interpolated.discard(f)
    if corners:
        H=cv.getPerspectiveTransform(np.float32(corners).reshape(4,2),np.float32([[0,0],[1,0],[1,1],[0,1]]))
    shots=[]
    for e in events:
        event=dict(frame=index(e['t']),side=e['side'],stroke=e['stroke'],note=e['note'])
        if e.get('auto'):event.update(automatic=True,check=e.get('check',True),evidence=e.get('reason'))
        speeds=e.get('speeds')
        if isinstance(speeds,list) and len(speeds)==3 and any(v is not None for v in speeds):
            if all(v is None or (type(v) in [int,float] and 0<=v<=limit) for v,limit in zip(speeds,[80,400,80])):
                event['speeds']=speeds
        if shots and shots[-1]['frame']==event['frame']:shots[-1]=event
        else:shots.append(event)
    for f,v in track['head'].items():
        s=min(shots,key=lambda q:abs(q['frame']-f))
        if abs(s['frame']-f)<=10:s.setdefault('racket',[]).append([f,*v])
    for s in shots:
        if 'racket' in s:s['racket'].sort()
    for f in sorted(track['land']):
        s=next((x for x in shots[::-1] if x['frame']<=f),None)
        if not s or 'bounce' in s:continue
        track['ball'][f]=track['land'][f]
        if corners:
            x,y=cv.perspectiveTransform(np.float32([[track['land'][f]]]),H)[0,0]
            if 0<=x<=1 and 0<=y<=1:s['bounce']=[f,round(float(x),4),round(float(y),4)]
        elif f in projected:s['bounce']=[f,*projected[f]]
    ball=[];earlier=None
    for f in sorted(track['ball']):
        p=track['ball'][f]
        if not auto and earlier is not None and f-earlier<=.15*fps:
            prev=track['ball'][earlier]
            for t in range(earlier+1,f):
                ball.append([t,*[round(x+(y-x)*(t-earlier)/(f-earlier),1) for x,y in zip(prev,p)]])
        ball.append([f,*p]);earlier=f
    d=dict(title=title,event='TENNIS',round='回合复盘',date='',players=[p0,p1],score='逐拍回看',source='球路与落点按原片标记' if corners else '未校准场地，落点图留空',credit=title,size=[w,h],fps=fps,first=start,last=end,shots=shots,ball=ball,replays=[])
    d['date']=str(r.get('date') or '').strip()[:32]
    if any(s.get('speeds') for s in shots):
        d['source']='本拍速度由使用者填写'
    if auto:
        d.update(automatic=True,score='自动初稿 · 可手动校正',source='单机位估算',pose={},pose_far={},interp=sorted(interpolated),cuts=auto.get('cuts',[0]))
        for t,near,far in auto.get('bones',[]):
            if start<=t<=end:
                for key,joints in zip(('pose','pose_far'),(near,far)):
                    if len(joints)==12:d[key][str(t)]=[((np.asarray(q)-off)/m).round(1).tolist() if q else None for q in joints]
    Path(out).write_text(json.dumps(d,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('tags');p.add_argument('output');p.add_argument('--court',type=float,nargs=8,help='Singles corners in source video pixels, far left, far right, near right, near left')
    a=p.parse_args();convert(a.video,a.tags,a.output,a.court)

"""Render an offline annotated tennis review. Usage: python render.py original.mp4 review.json report.mp4"""
import argparse,json,os,subprocess,sys,tempfile,shutil
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image,ImageFont,ImageDraw
from timing import first_pts
try:
 import imageio_ffmpeg
 ff=imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:ff=shutil.which('ffmpeg')
cv.setNumThreads(3)
DARK='#081520';CARD='#102531';TEXT='#f2f8f8';MUTE='#a1b8c5';LINE='#2b4654';LIME='#d4fa70';BLUE='#6edbfa';ORANGE='#ffad60'
COL=[LIME,BLUE]
def rgb(s):return tuple(bytes.fromhex(s[1:]))
def bgr(s):return rgb(s)[::-1]
@lru_cache(None)
def font(n,b):
 files=[os.getenv('RALLY_FONT',''),'C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc','/System/Library/Fonts/PingFang.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc']
 for f in files:
    if f and Path(f).is_file():return ImageFont.truetype(f,n)
 raise RuntimeError('Set RALLY_FONT to a local CJK TTF, OTF or TTC file')
def put(a,x,y,t,z=23,col=TEXT,b=0,align='la',width=0):
 t=str(t)
 while width and font(z,b).getlength(t)>width and z>12:z-=1
 a.text((x,y),t,fill=col,font=font(z,b),anchor=align)
def line(a,x,y,x1,y1,c=LINE,w=1):a.line((x,y,x1,y1),fill=c,width=w)
def path(im,points,c,w):
 if len(points)<2:return
 p=np.int32(points)
 cv.polylines(im,[p],False,(14,26,30),w+3,cv.LINE_AA)
 cv.polylines(im,[p],False,bgr(c),w,cv.LINE_AA)
def ring(im,x,y,r,c):
 cv.circle(im,(x,y),r,(26,23,14),5,cv.LINE_AA)
 cv.circle(im,(x,y),r,bgr(c),2,cv.LINE_AA)
class Scene:
 def __init__(self,d):
    d['players']=[str(q or '').strip() or '球员 '+'AB'[w] for w,q in enumerate(d.get('players') or ['',''])]
    self.d=d;self.sh=d['shots'];self.F=d['fps']
    self.balls={q[0]:q[1:] for q in d['ball']}
    self.cuts=set(d.get('cuts',[]));self.inferred=set(d.get('interp',[]))
    if d.get('ball_xyz'):
        # Denoise only inside a flight segment. Never smooth across a strike, bounce or gap.
        breaks={s['frame'] for s in self.sh}|{s['bounce'][0] for s in self.sh if s.get('bounce')}
        raw=self.balls.copy()
        for n in raw:
            if all(p in raw for p in range(n-2,n+3)) and not breaks.intersection((n-1,n,n+1)):
                self.balls[n]=np.average([raw[p] for p in range(n-2,n+3)],weights=[1,4,6,4,1],axis=0)
    self.dash=None
    if d.get('ball_xyz') or 'players_uv' in d or any('contact_uv' in s for s in self.sh):
        from dashboard import Dashboard
        self.dash=Dashboard(d,put)
    self.W,self.H=d['size'];self.m=min(1280/self.W,720/self.H)
    self.w,self.h=round(self.W*self.m),round(self.H*self.m)
    self.x,self.y=(1280-self.w)//2,(720-self.h)//2
 def xy(self,p):return (round(p[0]*self.m)+self.x,round(p[1]*self.m)+self.y)
 @lru_cache(maxsize=5)
 def background(self,j,k,rep,hold,end,phase):
    d=self.d;s=self.sh[j];col=COL[s['side']]
    im=Image.new('RGB',(1680,944),DARK);a=ImageDraw.Draw(im)
    if self.dash:
        side_panel=self.dash.panel(j,k,hold,rep,phase)
    else:
        speeds=s.get('speeds') if phase!='before' else None
        speeds=speeds or [None,None,None]
        for w,x in enumerate([0,1120]):
            v=speeds[w*2]
            put(a,x+35,19,'AB'[w]+'   '+d['players'][w],34,COL[w],1,width=268 if v is not None else 485)
            put(a,x+37,63,'近端' if not w else '远端',16,MUTE)
            if v is not None:
                put(a,x+529,20,f'{v:.1f} km/h',31,TEXT,1,'ra',width=205)
                put(a,x+529,62,'本拍跑速',16,MUTE,0,'ra')
        line(a,560,20,560,82);line(a,1120,20,1120,82)
        put(a,702,27,'球速',31,ORANGE,1)
        put(a,997,24,('—' if speeds[1] is None else f'{speeds[1]:.0f}')+'  km/h',33,ORANGE,1,'ra')
        a.rectangle((1280,102,1679,821),fill=CARD)
        status='击球定格' if hold else '半速回看' if rep else '准备击球' if phase=='before' else '触球时刻' if phase=='strike' else '回合追踪'
        put(a,1314,127,status,20,col if phase=='strike' else MUTE)
        put(a,1642,122,f'{j+1:02}  /  {len(self.sh):02}',24,col,1,'ra')
        line(a,1314,169,1646,169)
        put(a,1314,186,d['players'][s['side']],25,col,1,width=323)
        put(a,1314,229,s['stroke'],40,TEXT,1,width=323)
        put(a,1315,282,('首次触球时间  ' if phase=='before' else '触球参考帧  ')+f"{s['frame']/self.F:.2f} s",15,MUTE)
        put(a,1315,310,'落点分布',21,TEXT,1)
        put(a,1646,312,'估计位置',17,MUTE,0,'ra')
        X=1387;Y=370;w=186;h=390
        a.rectangle((X,Y,X+w,Y+h),fill='#193c49',outline='#b7cdd3',width=2)
        for x in [X+23,X+w-23]:line(a,x,Y,x,Y+h,'#9cbac1',2)
        for y in [Y+90,Y+h-90]:line(a,X+23,y,X+w-23,y,'#9cbac1',2)
        line(a,X+w/2,Y+90,X+w/2,Y+h-90,'#9cbac1',2)
        line(a,X-8,Y+h/2,X+w+8,Y+h/2,TEXT,3)
        put(a,1480,341,d['players'][1],16,BLUE,0,'ma',width=310)
        put(a,1480,769,d['players'][0],16,LIME,0,'ma',width=310)
        for g in range(k):
            q=self.sh[g];bn=q.get('bounce')
            if not bn:continue
            x=X+23+140*bn[1];y=Y+h*bn[2];c=COL[q['side']]
            r=8 if j==g else 6
            if j==g:
                a.ellipse((x-14,y-14,x+14,y+14),outline=c,width=2)
                tx=1324 if x<1480 else 1635
                line(a,x,y,tx,y,c,2);a.rounded_rectangle((tx-21,y-16,tx+21,y+15),7,fill=c)
                put(a,tx,y-1,f'{g+1:02}',18,DARK,1,'mm')
            a.ellipse((x-r,y-r,x+r,y+r),fill=c,outline=DARK,width=2)
    if not rep:
        title='    /    '.join(str(z) for z in (d.get('title'),d.get('date')) if z)
        put(a,34,842,title or '网球复盘',25,TEXT,1,width=544)
        caption=d.get('score','')
        if d.get('footage_credit'):caption+='    /    '+d['footage_credit']
        else:caption='   ·   '.join(filter(None,[caption,d.get('source')]))
        put(a,35,889,caption,17,MUTE,width=550)
    else:
        hasr=any(q.get('racket') for q in self.sh)
        put(a,34,844,('技术回看   /   橙线为拍头路径' if hasr else '技术回看') if not end else ('全场赛果   /   '+d['round'] if d.get('result') else '回合复盘'),21,ORANGE,1,width=545)
        put(a,34,886,d['credit'] if end else d['source'],19,TEXT,width=550)
    line(a,610,847,610,912)
    advice=s['note'] or ('观察来球与准备动作' if phase=='before' else f"第 {j+1:02} 拍    {d['players'][s['side']]} · {s['stroke']}")
    extra=s.get('insight') if rep and self.dash else None
    put(a,650,839 if extra else 854,advice,29,TEXT,1,width=993)
    if extra:put(a,651,889,extra,21,col,width=986)
    bg=np.asarray(im)[:,:,::-1].copy()
    if self.dash:bg[102:822,1280:]=side_panel
    return bg
 def frame(self,f,i,rep=False,hold=False,end=False):
    j=max([a for a,s in enumerate(self.sh) if s['frame']<=i] or [0])
    k=max([a+1 for a,s in enumerate(self.sh) if s.get('bounce',[1e9])[0]<=i] or [0])
    s=self.sh[j];hit=s['frame'];col=COL[s['side']]
    phase='before' if i<hit else 'strike' if i-hit<self.F*.19 else 'moving'
    target=self.background(j,k,rep,hold,end,phase).copy()
    im=target[102:822,:1280]
    if self.w<900 and self.d.get('broadcast'):
        tile=cv.resize(f,(24,35),interpolation=cv.INTER_AREA)
        backdrop=cv.GaussianBlur(tile,(9,9),3)
        im[:]=cv.resize(cv.convertScaleAbs(backdrop,alpha=.36),(1280,720))
    im[self.y:self.y+self.h,self.x:self.x+self.w]=cv.resize(f,(self.w,self.h))
    if i in self.balls:
        points=[]
        for t in range(max(i-round(self.F*.39),hit if i>=hit else self.d['first']),i+1):
            if t in self.cuts:points=[]
            if t in self.balls:
                pos=self.xy(self.balls[t])
                if points and self.d.get('automatic') and np.linalg.norm(np.subtract(points[-1],pos))>max(48,4200/self.F):points=[]
                points.append(pos)
            else:points=[]
        if len(points)>=2:
            half=len(points)//2;path(im,points[:half+1],col,2);path(im,points[half:],col,4)
        x,y=self.xy(self.balls[i])
        if i in self.inferred:
            for u in range(0,360,60):cv.ellipse(im,(x,y),(11,11),0,u,u+34,bgr(col),2,cv.LINE_AA)
        else:ring(im,x,y,13 if hold else 10,col)
    if k==j+1 and 'bounce' in s:
        t=s['bounce'][0]
        if t in self.balls and i-t<self.F*.32:
            x,y=self.xy(self.balls[t])
            for c,w in [(DARK,5),(col,3)]:cv.ellipse(im,(x,y+4),(19,7),0,0,360,bgr(c),w,cv.LINE_AA)
    if rep or (not self.d.get('replays') and not self.d.get('broadcast')):
        for bone_key in ('pose','pose_far'):
            q=self.d.get(bone_key,{}).get(str(i))
            if not q:continue
            for l,r in [(0,1),(6,7),(0,6),(1,7),(0,2),(1,3),(2,4),(3,5),(6,8),(7,9),(8,10),(9,11)]:
                if q[l] and q[r]:path(im,[self.xy(q[l]),self.xy(q[r])],BLUE if bone_key=='pose_far' else TEXT if r<8 else LIME,2)
            for a in q:
                if a:
                    pos=self.xy(a);cv.circle(im,pos,4,bgr(DARK),-1,cv.LINE_AA);cv.circle(im,pos,3,bgr(BLUE),-1,cv.LINE_AA)
        for ev in self.sh:
            if -6<=i-ev['frame']<=10:
                coords=[self.xy(z[1:]) for z in ev.get('racket',[]) if z[0]<=i]
                path(im,coords,ORANGE,4)
                for a in coords:cv.circle(im,a,4,bgr(ORANGE),-1,cv.LINE_AA)
    g=(i-self.d['first'])/max(1,self.d['last']-self.d['first'])
    cv.line(target,(0,822),(round(1279*g),822),bgr(col),3)
    if self.dash:self.dash.paint(target,i,j,hold)
    return target
def render(source,study,dst,summary=None,progress=None):
 d=json.loads(Path(study).read_text('utf8'));S=Scene(d)
 v=cv.VideoCapture(str(source));F=v.get(5)
 if not v.isOpened() or abs(F-S.F)>.1:raise ValueError('Input video or FPS mismatch')
 if (v.get(3),v.get(4))!=(S.W,S.H):raise ValueError('Input dimensions differ')
 if Path(dst).resolve() in [Path(source).resolve(),Path(study).resolve()]:raise ValueError('Use a new output file')
 if summary:
    if not S.dash:raise ValueError('A speed summary requires calibrated court positions')
    if Path(summary).resolve() in [Path(path).resolve() for path in (source,study,dst)]:raise ValueError('Choose a separate summary image path')
    Image.fromarray(S.dash.summary()[:,:,::-1]).save(summary)
 if not ff:raise RuntimeError('Install imageio-ffmpeg or add ffmpeg to PATH')
 start=d['first'];last=d['last'];N=round((last-start+1)*30/F)
 if not (0<=start<=last<int(v.get(7))) or N<1:raise ValueError('Invalid time interval')
 times0=[s['frame'] for s in d['shots']]
 if not times0 or times0!=sorted(set(times0)) or not start<=times0[0]<=times0[-1]<=last:raise ValueError('Expected distinct, chronological contacts inside the chosen interval')
 for a,b,n in d.get('replays',[]):
    if not 0<=n<len(S.sh) or not start<=a<=times0[n]<=b<=last:raise ValueError('Replay window must contain its strike')
 print('Review:',len(times0),'draft strikes,' if d.get('automatic') else 'confirmed strikes,',sum('bounce' in t for t in S.sh),'bounces,',len(d.get('replays',[])),'replays, frames',start,'to',last)
 with tempfile.TemporaryDirectory() as td:
    video=str(Path(td)/'visuals.mp4')
    enc=subprocess.Popen([ff,'-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s','1680x944','-r','30','-i','pipe:0','-c:v','libx264','-threads','6','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',video],stdin=subprocess.PIPE)
    def write(x,t=1):
        raw=x.tobytes()
        for _ in range(t):enc.stdin.write(raw)
    try:
        for g,(a,b,n) in enumerate([[start,last,-1]]+d.get('replays',[])):
            rep=g>0;freeze=S.sh[n]['frame'] if rep else -1
            v.set(1,a);cur=a-1;did=False
            times=[a+round(t*F/(60 if rep else 30)) for t in range(max(1,round((b-a+1)*(60 if rep else 30)/F)))]
            if rep and a<=freeze<=b:times[min(range(len(times)),key=lambda k:abs(times[k]-freeze))]=freeze
            for ix,i in enumerate(times):
                i=min(i,b)
                while cur<i:
                    ok,f=v.read();cur+=1
                    if not ok:raise ValueError(f'Cannot read frame {cur}')
                hold=i==freeze and not did
                end=(rep and g==len(d.get('replays',[])) and ix>len(times)-39)
                out=S.frame(f,i,rep,hold,end)
                write(out,38 if hold else 1)
                if hold:did=True
                if progress and (ix%15==0 or ix==len(times)-1):
                    portion=(ix+1)/len(times)
                    nrep=len(d.get('replays',[]))
                    progress(2+int((73 if nrep else 86)*portion if not rep else 73+13*(g-1+portion)/nrep))
            if rep and g==len(d['replays']):write(out,26 if S.dash else 38)
        if progress:progress(89)
        if S.dash and S.dash.flights and d.get('perspective_replay'):
            from theatre import replay
            replay(S,v,write)
        if S.dash and d.get('pace_summary') and (len(S.sh)<=16 or d.get('broadcast')):
            for page in range((len(S.sh)+29)//30):
                write(S.dash.summary(page),174 if len(S.sh)<=16 else 222)
    finally:
        enc.stdin.close();v.release()
        if enc.wait():raise RuntimeError('Encoding failed')
    if progress:progress(96)
    subprocess.run([ff,'-v','error','-y','-i',video,'-ss',str(start/F+first_pts(source)),'-t',str(N/30),'-i',str(source),'-map','0:v','-map','1:a:0?','-c:v','copy','-c:a','aac','-af',f'afade=t=out:st={max(0,N/30-.3)}:d=0.3,apad','-shortest','-movflags','+faststart',str(dst)],check=True)
if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('video');ap.add_argument('review');ap.add_argument('out')
 ap.add_argument('--summary',type=Path,help='Also save a calibrated rally summary as a still image')
 x=ap.parse_args();render(x.video,x.review,x.out,x.summary)


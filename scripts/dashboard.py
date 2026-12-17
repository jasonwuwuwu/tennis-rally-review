"""Speed header, on-court positions and rally summary for calibrated footage."""
from functools import lru_cache
from PIL import Image,ImageDraw
import numpy as np
from pace import Pace,display,valid
BG='#081520'; PANEL='#102531'; LINE='#2b4654'; FG='#f2f8f8'; SOFT='#aec3cd'
COL=['#d4fa70','#6edbfa']; GOLD='#ffb66d'
def bgr(c):return tuple(bytes.fromhex(c[1:]))[::-1]
def rule(a,x,y,r,b):a.line((x,y,r,b),fill=LINE,width=2)
def bgr_image(im):return np.asarray(im)[:,:,::-1].copy()
class Dashboard:
    def __init__(self,d,put):
        self.d=d;self.p=Pace(d);self.put=put
        self.sh=d['shots']; self.names=d['players']
        self.period=max(1,round(self.p.F/6))
        self.flights=None
        fm=d.get('broadcast')
        if fm:
            self.p.peaks=fm['peaks'];self.p.totals=fm['totals']
            self.p.speeds=[r['kmh']for r in fm['rows']];self.p.dist=[r.get('metres')for r in fm['rows']]
            self.p.flight=[q.get('seconds',dt) for q,dt in zip(fm['rows'],self.p.flight)]
            for side,trace in enumerate(fm['runs']):
                self.p.runs[side][:]=np.nan
                for t,q in trace.items():
                    i=int(t)
                    if i<len(self.p.runs[side]) and q[2] is not None:self.p.runs[side][i]=q[2]
        if d.get('ball_xyz') or fm:
            from perspective import Flights
            self.flights=Flights(d,self.p)
        self.peak=max([v for v in self.p.peaks if valid(v)]+[1])
    @lru_cache(maxsize=4)
    def header(self,t,j,pre):
        p=self.p;put=self.put
        im=Image.new('RGB',(1680,102),BG);a=ImageDraw.Draw(im)
        for side,x in enumerate([0,1120]):
            c=COL[side]
            a.rounded_rectangle((x+31,23,x+79,77),10,fill=c)
            put(a,x+55,48,'AB'[side],29,BG,1,'mm')
            put(a,x+98,10,self.names[side],33,c,1,width=238)
            put(a,x+99,57,'横移估算' if self.d.get('broadcast',{}).get('low') else '跑速估算',18,SOFT)
            v=p.at(side,t)
            put(a,x+432,44,display(v,1),49,FG,1,'rm',width=133)
            put(a,x+448,48,'km/h',22,SOFT,0,'lm')
            # Short time series, in the player's colour. Units and scale match for both players.
            left=x+340
            a.line((left,84,x+508,84),LINE,2)
            if valid(v):
                xs=range(t-round(2*self.p.F),t+1,max(1,round(self.p.F/30)))
                points=[]
                for f in xs:
                    m=p.at(side,f)
                    if not valid(m):points=[];continue
                    points.append((left+168*(1-(t-f)/(2*self.p.F)),84-12*min(1,m/self.peak)))
                if len(points)>1:a.line(points,fill=c,width=2,joint='curve')
                a.ellipse((x+505,81-12*min(1,v/self.peak),x+511,87-12*min(1,v/self.peak)),fill=c)
        rule(a,560,17,560,84);rule(a,1119,17,1119,84)
        v=None if pre else p.speeds[j]
        a.ellipse((616,28,660,72),fill=GOLD)
        a.arc((587,15,634,63),270,106,fill=BG,width=3)
        a.arc((642,36,686,84),103,281,fill=BG,width=3)
        put(a,679,11,'球速估算',32,GOLD,1)
        put(a,680,57,'首跳前水平均速',18,SOFT)
        put(a,977,45,display(v),55,GOLD,1,'rm',width=139)
        put(a,992,49,'km/h',22,SOFT,0,'lm')
        return bgr_image(im)
    def panel(self,j,k,hold,rep,phase):
        im=Image.new('RGB',(400,720),PANEL)
        a=ImageDraw.Draw(im);put=self.put
        s=self.sh[j];c=COL[s['side']];p=self.p;pre=phase=='before'
        status='击球定格' if hold else '半速回看' if rep else '准备击球' if pre else '触球时刻' if phase=='strike' else '回合追踪'
        put(a,22,14,f'{j+1:02} / {len(self.sh):02}',22,c,1,width=105)
        put(a,121,15,status,19,SOFT)
        put(a,377,11,'AB'[s['side']]+'  '+s['stroke'],24,c,1,'ra',width=166)
        d=None if pre else p.dist[j];dt=None if pre else p.flight[j]
        put(a,22,60,'水平距离',17,SOFT)
        put(a,101,55,display(d,1)+' m',22,FG,1,width=95)
        put(a,208,60,'飞行',17,SOFT)
        put(a,377,55,display(dt,2)+' s',22,FG,1,'ra')
        rule(a,22,100,378,100)
        if self.flights:
            put(a,21,113,'球路透视',22,FG,1)
            put(a,378,117,'单机位示意',17,SOFT,0,'ra')
            rule(a,22,350,378,350)
            oy=365
        else:
            put(a,23,130,self.names[s['side']],31,c,1,width=350)
            put(a,23,185,'触球时间   '+f"{s['frame']/p.F:.2f} s",21,SOFT)
            rule(a,22,244,378,244)
            oy=262
        put(a,22,oy,'跑位与落点',22,FG,1)
        a.polygon([(231,oy+8),(224,oy+21),(238,oy+21)],fill=SOFT)
        put(a,246,oy+3,'球员',16,SOFT)
        a.ellipse((307,oy+9,318,oy+20),fill=SOFT)
        put(a,327,oy+3,'落点',16,SOFT)
        x0,y0=self.xy((0,0));x1,y1=self.xy((1,1))
        h=y1-y0;serve=round(.231*h);net=(y1+y0)//2
        a.rectangle((x0-26,y0,x1+26,y1),fill='#173b48',outline='#8dabb7',width=2)
        a.rectangle((x0,y0,x1,y1),fill='#1b4856',outline='#b6ccd4',width=2)
        for y in [y0+serve,y1-serve]:a.line((x0,y,x1,y),fill='#a1c1c8',width=2)
        a.line((200,y0+serve,200,y1-serve),fill='#a1c1c8',width=2)
        a.line((87,net,313,net),fill=FG,width=3)
        for g in range(k):
            b=self.sh[g].get('bounce')
            if not b:continue
            x,y=self.xy(b[1:])
            if not (22<x<378 and oy+32<y<706):continue
            col=COL[self.sh[g]['side']]
            r=8 if g==j else 6
            if g==j:
                tx=50 if x<200 else 350
                a.line((x,y,tx,y),fill=col,width=2)
                a.ellipse((x-14,y-14,x+14,y+14),outline=col,width=2)
                a.rounded_rectangle((tx-20,y-15,tx+20,y+15),6,fill=col)
                put(a,tx,y-1,f'{g+1:02}',18,BG,1,'mm')
            a.ellipse((x-r,y-r,x+r,y+r),fill=col,outline=BG,width=2)
        return bgr_image(im)
    def xy(self,q):
        width,top,h=(146,444,207) if self.flights else (158,364,278)
        return (round(200+width*(q[0]-.5)),round(top+h*q[1]))
    def paint(self,target,t,j,hold):
        f=t if hold else max(self.p.first,round((t-self.p.first)/self.period)*self.period+self.p.first)
        f=min(f,self.p.last)
        if abs(self.sh[j]['frame']-t)<self.period/2:f=self.sh[j]['frame']
        target[:102,:]=self.header(f,j,t<self.sh[j]['frame'])
        if self.flights:target[257:435,1298:1662]=self.flights.thumbnail(t,j,hold)
        import cv2 as cv
        for w,track in enumerate(self.p.tracks):
            win=track[max(0,t-self.p.first-round(.90*self.p.F)):t-self.p.first+1]
            path=[]
            for q in win:
                if not np.isfinite(q).all():path=[];continue
                x,y=self.xy(q)
                if not (10<=x<390 and (399 if self.flights else 298)<y<708):path=[];continue
                path.append((1280+x,102+y))
            if not path:continue
            col=bgr(COL[w])
            if len(path)>1:
                cv.polylines(target,[np.int32(path)],False,bgr(BG),5,cv.LINE_AA)
                cv.polylines(target,[np.int32(path)],False,col,2,cv.LINE_AA)
            x,y=path[-1];a=1 if w==0 else -1
            pts=np.int32([[x,y-10*a],[x-9,y+7*a],[x+9,y+7*a]])
            cv.polylines(target,[pts],True,bgr(BG),5,cv.LINE_AA)
            cv.fillConvexPoly(target,pts,col,cv.LINE_AA)
    def summary(self,page=0):
        im=Image.new('RGB',(1680,944),BG);a=ImageDraw.Draw(im)
        p=self.p;put=self.put
        a.rounded_rectangle((46,43,55,119),4,fill=COL[0])
        put(a,78,29,self.d.get('pace_headline','这一分的速度变化'),43,FG,1,width=1080)
        put(a,80,94,'    /    '.join(str(v) for v in (self.d['title'],self.d['round'],self.d['date']) if v),20,SOFT,width=1010)
        put(a,1626,41,f'{len(self.sh):02} 拍    /    {(p.stop-p.start)/p.F:.2f} 秒',32,FG,1,'ra')
        put(a,1626,94,'从首拍触球算至末拍首跳' if self.sh[-1].get('bounce') else '首拍至末拍触球 · 视频时间',19,SOFT,0,'ra')
        detail=self.d.get('broadcast',{});low=detail.get('low',False)
        for w,x in enumerate([48,856]):
            c=COL[w];right=x+776
            a.rounded_rectangle((x,159,right,388),21,fill=PANEL)
            put(a,x+31,180,'AB'[w]+'   '+self.names[w],31,c,1,width=570)
            put(a,right-32,185,'近端' if w==0 else '远端',20,SOFT,0,'ra')
            rule(a,x+31,236,right-31,236)
            opts=[i for i,v in enumerate(p.speeds) if self.sh[i]['side']==w and valid(v)]
            best=max(opts,key=lambda i:p.speeds[i]) if opts else None
            label='最快一拍' if best is None else f'最快一拍   #{best+1:02}'
            partial=detail.get('part',[False,False])[w]
            span=('横移' if low else '移动')+'距离'+(' · 有效片段' if partial else '')
            fields=[('横移峰值' if low else '跑速峰值',display(p.peaks[w],1),'km/h'),(span,display(p.totals[w],1),'m'),(label if best is not None else '最快一拍',display(p.speeds[best] if opts else None),'km/h')]
            for r,(name,v,unit) in enumerate(fields):
                x0=x+[32,284,525][r];put(a,x0,258,name,21,SOFT)
                put(a,x0,297,v,46,FG if r<2 else c,1)
                put(a,x0+131,326,unit,20,SOFT,width=78)
        put(a,53,427,'逐拍球速',31,FG,1)
        if len(self.sh)>30:put(a,1003,437,f'{page+1} / {(len(self.sh)+29)//30}',20,SOFT)
        put(a,234,439,'触球至首跳的水平平均速度   /   km/h',19,SOFT)
        for pos,w in [(1172,0),(1445,1)]:
            a.ellipse((pos,443,pos+14,457),fill=COL[w])
            put(a,pos+25,431,self.names[w],22,COL[w],1,width=217 if not w else 159)
        base=721
        a.line((56,base,1624,base),LINE,2)
        start=page*30;count=min(30,len(self.sh)-start);pitch=1568/max(1,count)
        maxv=max([v for v in p.speeds if valid(v)]+[1])
        for i in range(start,start+count):
            v=p.speeds[i];center=round(56+(i-start+.5)*pitch);width=min(78,round(.56*pitch))
            top=base-int(177*v/maxv) if valid(v) else base
            co=COL[self.sh[i]['side']]
            if top<base:
                a.rounded_rectangle((center-width//2,top,center+width//2,base),7,fill=co)
                if top+7<base:a.rectangle((center-width//2,base-7,center+width//2,base),fill=co)
            put(a,center,top-51,display(v),29,FG,1,'ma',width=int(pitch-6))
            put(a,center,base+12,f'#{i+1:02}',20,co,1,'ma')
            put(a,center,base+45,self.sh[i]['stroke'],20,SOFT,0,'ma',width=int(pitch-5))
        rule(a,50,825,1630,825)
        label='全场赛果' if self.d.get('result') else '回合复盘'
        put(a,52,852,label,21,GOLD,1)
        put(a,52,886,self.d['credit'],22,FG,1,width=611)
        put(a,1627,849,'低机位仅统计横移。球速按水平距离与飞行时间计算。' if low else '跑速取 0.5 秒内的场上位移，球速按水平距离和飞行时间计算。',20,FG,0,'ra')
        put(a,1627,885,detail.get('summaryNote') or '单机位估算，供复盘参考。球速与发球测速仪读数口径不同。',18,SOFT,0,'ra')
        return bgr_image(im)


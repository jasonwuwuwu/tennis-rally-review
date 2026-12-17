"""Bring the court forward for an enlarged, synchronized, virtual-camera replay."""
from functools import lru_cache
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw
from perspective import Court
from dashboard import FG,SOFT,COL,PANEL,BG,GOLD,bgr_image

def replay(scene,video,write):
    d=scene.d;dash=scene.dash
    first,last=d['perspective_replay']
    if not (0<=first<=last<len(scene.sh)):raise ValueError('Invalid perspective_replay shot indices')
    start=scene.sh[first]['frame'];s=scene.sh[last]
    end=min(scene.sh[last+1]['frame']-1 if last+1<len(scene.sh) else d['last'],s.get('bounce',[s['frame']])[0]+round(.24*scene.F))
    if end<=start:return
    video.set(1,start);cur=start-1
    indices=sorted(set((first,last))) if d.get('broadcast') else list(range(first,last+1))
    spans=[(start,end)]
    if d.get('broadcast') and last!=first and (last!=first+1 or scene.sh[last]['frame']-scene.sh[first].get('bounce',[start])[0]>.65*scene.F):
        spans=[(start,scene.sh[first].get('bounce',[start])[0]),(scene.sh[last]['frame'],end)]
    times=[min(b,a+round(i*scene.F/60)) for a,b in spans for i in range(max(1,round((b-a+1)*60/scene.F)))]
    count=len(times)
    put=dash.put
    @lru_cache(maxsize=6)
    def key(j):
        base=Image.new('RGB',(1280,720),BG);a=ImageDraw.Draw(base)
        put(a,42,21,'球路透视',33,FG,1)
        put(a,225,34,'半速回看    /    单机位估算',20,SOFT)
        name=d['players'][scene.sh[j]['side']]
        put(a,1230,25,name+'   ·   '+scene.sh[j]['stroke'],28,COL[scene.sh[j]['side']],1,'ra',width=565)
        for number,k in enumerate(indices):
            shot=scene.sh[k];col=COL[shot['side']]
            if k>j:continue
            x=54+number*425
            a.line((x,661,x+44,661),fill=col,width=6)
            put(a,x+60,644,f"第 {k+1:02} 拍   "+shot['stroke'],23,col,1,width=320)
        put(a,1234,646,'虚线为地面投影',19,SOFT,0,'ra')
        cap=Image.new('RGB',(400,32),PANEL);c=ImageDraw.Draw(cap)
        put(c,18,-1,'同步原画',22,FG,1)
        put(c,378,1,'0.5×',19,SOFT,1,'ra')
        footer=Image.new('RGB',(610,117),BG);f=ImageDraw.Draw(footer)
        text=('球路对比   /   第 '+str(first+1)+'、'+str(last+1)+' 拍') if first!=last else '球路透视   /   第 '+str(first+1)+' 拍'
        put(f,34,15,text,23,GOLD,1)
        put(f,35,60,d['source'],17,SOFT,width=550)
        return bgr_image(base),bgr_image(cap),bgr_image(footer)
    for ix in range(count):
        t=times[ix]
        if t-cur>max(scene.F,60):video.set(1,t);cur=t-1
        while cur<t:
            ok,im=video.read();cur+=1
            if not ok:raise ValueError('Cannot decode perspective replay')
        j=max(k for k in indices if scene.sh[k]['frame']<=t)
        phase=ix/max(1,count-1)
        smooth=.5-.5*np.cos(np.pi*phase)
        court=Court(1280,536,yaw=49+28*smooth,tilt=28-14*smooth,dist=42)
        out=scene.frame(im,t,True,False,False)
        original=cv.resize(out[102:822,:1280],(364,205),interpolation=cv.INTER_AREA)
        base,cap,footer=key(j)
        out[102:822,:1280]=base
        out[179:715,:1280]=court.display(*dash.flights.args(t,j,compare=indices))
        out[204:236,1280:]=cap
        out[236:441,1298:1662]=original
        out[827:,0:610]=footer
        write(out)
    write(out,22)

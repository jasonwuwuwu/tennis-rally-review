"""Turn sparse, checked video-pixel anchors into renderer input. Optionally refine with motion candidates and local RTMPose."""
import argparse, json, math
from pathlib import Path
import cv2 as cv
import numpy as np

def fill(d, opts, first, gap, radius):
    kept={int(t):[float(x),float(y)] for t,x,y in d['ball']}
    ts=sorted(kept); count=0
    for t,u in zip(ts,ts[1:]):
        if (u-t)/d['fps']>gap:continue
        a,b=kept[t],kept[u]
        for i in range(t+1,u):
            p=[x+(z-x)*(i-t)/(u-t) for x,z in zip(a,b)]
            if opts and 0<=i-first<len(opts):
                hits=[]
                for x,y,s,area in opts[i-first]:
                    dist=math.hypot(x-p[0],y-p[1])
                    if s>=25 and dist<radius:hits.append((dist-.045*min(s,130),x,y))
                if hits:
                    _,x,y=min(hits);p=[x,y];count+=1
            kept[i]=[round(x,1) for x in p]
    d['ball']=[[k,*kept[k]] for k in sorted(kept)]
    print(f'{len(ts)} anchors, {count} motion matches, {len(kept)-len(ts)-count} interpolated positions')

def pose(d,video,model):
    """RTMPose COCO body, SimCC 192x256. Box [cx,cy,width,dx,dy,half_window_frames] at the impact frame."""
    v=cv.VideoCapture(str(video))
    if not v.isOpened() or [int(v.get(3)),int(v.get(4))]!=d['size'] or abs(v.get(5)-d['fps'])>.1:raise ValueError('Wrong video format or FPS')
    from models import read_model
    net=read_model(model)
    poses=d.setdefault('pose',{})
    for s in d['shots']:
        if 'box' not in s:continue
        x,y,w,dx,dy,span=s['box'];t=s['frame']
        start=max(d['first'],t-int(span));end=min(d['last'],t+int(span))
        v.set(1,start)
        for i in range(start,end+1):
            ok,im=v.read()
            if not ok:raise ValueError(f'Cannot decode frame {i}')
            u=x+dx*(i-t);z=y+dy*(i-t);m=192/w
            tile=cv.warpAffine(im,np.float32([[m,0,96-u*m],[0,m,128-z*m]]),(192,256))
            tile=(tile.astype(np.float32)-[103.53,116.28,123.675])/[57.375,57.12,58.395]
            net.setInput(cv.dnn.blobFromImage(tile.astype('float32'),swapRB=True))
            xx,yy=net.forward(net.getUnconnectedOutLayersNames())
            if xx.shape[1]<17 or xx.shape[2]!=384 or yy.shape[2]!=512:raise ValueError('Expected 192x256 RTMPose with SimCC split ratio 2')
            fx=(xx[0].argmax(1)/2-96)/m+u;fy=(yy[0].argmax(1)/2-128)/m+z
            cf=np.minimum(xx[0].max(1),yy[0].max(1))
            poses[str(i)]=[[int(round(fx[k])),int(round(fy[k]))] if cf[k]>.48 and 0<=round(fx[k])<d['size'][0] and 0<=round(fy[k])<d['size'][1] else None for k in range(5,17)]
    v.release()
    print(len(poses),'pose frames')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('anchors',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--motion',type=Path);p.add_argument('--motion-first',type=int)
    p.add_argument('--gap',type=float,default=.18);p.add_argument('--radius',type=float,default=5.2)
    p.add_argument('--video',type=Path);p.add_argument('--model',type=Path)
    p.add_argument('--no-pose',action='store_true',help='Skip neural pose estimation')
    a=p.parse_args()
    if any(a.output.resolve()==k.resolve() for k in [a.anchors,a.video,a.model,a.motion] if k):p.error('Use a separate output')
    d=json.loads(a.anchors.read_text('utf-8-sig')); motion=json.loads(a.motion.read_text('utf-8-sig')) if a.motion else None
    fill(d,motion,d['first'] if a.motion_first is None else a.motion_first,a.gap,a.radius)
    if a.model and not a.video:p.error('--model requires --video')
    if a.video and not a.no_pose and any('box' in s for s in d['shots']):
        from models import model_path
        pose(d,a.video,a.model or model_path('pose'))
    a.output.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf8')


"""Local motion filter for short baseline-camera sequences. Produces [x,y,contrast,area] lists on video grid."""
import cv2 as cv, numpy as np, json,sys
from pathlib import Path
from collections import deque
def run(path,start,stop):
 v=cv.VideoCapture(path)
 if not v.isOpened() or start<0 or stop<=start or stop>int(v.get(7)):
    raise ValueError('Invalid video or frame interval')
 v.set(1,max(0,start-2));Q=deque(maxlen=5)
 out=[]
 for j in range(max(0,start-2),stop+2):
    ok,im=v.read()
    if not ok:
        if j>=int(v.get(7)) and Q:Q.append(Q[-1])
        else:raise ValueError(f'Cannot read frame {j}')
    else:
        gray=im[:,:,1].copy()
        if j==0 and start<2:Q.extend([gray]*2)
        Q.append(gray)
    if j-2<start:continue
    diff=cv.subtract(Q[2],cv.addWeighted(Q[0],.5,Q[4],.5,0))
    s=cv.GaussianBlur(diff,(3,3),.8)
    mask=((s>21)&(Q[2]>105)).astype(np.uint8)
    count,labels,st,ct=cv.connectedComponentsWithStats(mask)
    good=np.where((st[:,4]>=4)&(st[:,4]<143)&(st[:,2]<20)&(st[:,3]<22))[0]
    out.append([[round(float(ct[k,0]),1),round(float(ct[k,1]),1),int(s[round(ct[k,1]),round(ct[k,0])]),int(st[k,4])] for k in good])
 v.release()
 return out
if __name__=='__main__':
 src,start,stop,dst=sys.argv[1:]
 if Path(src).resolve()==Path(dst).resolve():raise ValueError('Choose a separate output file')
 rows=run(src,int(start),int(stop))
 with open(dst,'w',encoding='utf8') as fp:json.dump(rows,fp,separators=(',',':'))

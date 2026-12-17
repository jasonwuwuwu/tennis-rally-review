"""Add verified ground positions to an annotated rally. Input points are floor projections in source pixels."""
import argparse,json
from pathlib import Path
import cv2 as cv
import numpy as np

def calibrate(d,reference):
    rows=np.asarray(reference['court'],float)
    if (rows.ndim!=2 or rows.shape[0]<1 or rows.shape[1]!=9 or not np.isfinite(rows).all()
        or np.any(np.diff(rows[:,0])<=0)):
        raise ValueError('Expected sorted camera rows [frame, x1,y1, ... ,x4,y4]')
    def uv(f,x,y):
        if not d['first']<=f<=d['last']:raise ValueError('Point outside video interval')
        if len(rows)>1 and not rows[0,0]<=f<=rows[-1,0]:raise ValueError('No camera calibration at this frame')
        corners=np.float32([np.interp(f,rows[:,0],v) for v in rows[:,1:].T]).reshape(4,2)
        if not cv.isContourConvex(corners) or cv.contourArea(corners,oriented=True)<1:
            raise ValueError('Provide singles corners in order, far left to far right to near right to near left')
        m=cv.getPerspectiveTransform(corners,np.float32([[0,0],[1,0],[1,1],[0,1]]))
        q=m@np.array([x,y,1.],float)
        if abs(q[-1])<1e-9 or not np.isfinite(q).all():raise ValueError('Point on horizon or invalid')
        return [round(float(v),6) for v in q[:2]/q[2]]
    tracks=reference.get('feet')
    if tracks is not None:
        if len(tracks)!=2:raise ValueError('Expected two player tracks')
        d['players_uv']=[[[f,*uv(f,x,y)] for f,x,y in track] for track in tracks]
    events={s['frame']:s for s in d['shots']}
    if len(events)!=len(d['shots']):raise ValueError('Repeated contact frame')
    for f,x,y in reference.get('contact_floor',[]):
        if f not in events:raise ValueError('No corresponding stroke for the contact projection')
        events[f]['contact_uv']=uv(f,x,y)
    for f,k,x,y in reference.get('bounce_floor',[]):
        if f not in events:raise ValueError('No corresponding stroke for the bounce')
        events[f]['bounce']=[k,*uv(k,x,y)]
    if 'players_uv' not in d and not any('contact_uv' in s for s in d['shots']):
        raise ValueError('Supply a verified player track or estimated contact projections')
    d['pace_summary']=reference.get('pace_summary',True)
    return d

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('review',type=Path);p.add_argument('floor',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    if a.out.resolve() in [a.review.resolve(),a.floor.resolve()]:p.error('Choose a separate output')
    load=lambda path: json.loads(path.read_text('utf-8-sig'))
    d=calibrate(load(a.review),load(a.floor))
    from pace import Pace
    Pace(d)
    a.out.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),'utf-8')


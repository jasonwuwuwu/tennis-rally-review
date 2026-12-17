"""Export a continuous three-column MP4 from the same dual report. Requires an installed CJK font."""
import argparse, json, sys, tempfile
from pathlib import Path
import cv2 as cv

def scene_data(s,source):
    if not s.get('film'):raise ValueError('请先使用当前版本生成双模式复盘。')
    fm=s['film'];F=s['fps'];rows=fm['rows']
    if not rows:raise ValueError('未能定位击球。可以在双模式报告中回看原片。')
    cap=cv.VideoCapture(str(source));w=int(cap.get(3));h=int(cap.get(4));n=int(cap.get(7));f=cap.get(5);cap.release()
    if not w or not h or abs(f-F)>.1 or abs(n-s['frames'])>2:raise ValueError('原片帧率或长度与复盘不符。')
    x0,y0,bw,bh=s['extent']
    def point(xy):return [round((xy[0]-x0)*w/bw,2),round((xy[1]-y0)*h/bh,2)]
    ball=[[int(t),*point(b)] for t,b in s['balls'].items()]
    interp=[int(t) for t,b in s['balls'].items() if len(b)>2 and b[2]]
    poses=[{},{}]
    for t,z in s['poses'].items():
        for i,track in enumerate(z):
            if track:poses[i][str(t)]=[point(q) if q else None for q in track]
    shots=[]
    for q,r in zip(rows,s['shots']):
        a=dict(q)
        if r['racket']:a['racket']=[[b[0],*point(b[1:])] for b in r['racket']]
        shots.append(a)
    label=fm['source']+'    /    ' if fm['source'] else ''
    label+=('低机位横移、球速和球路高度均为估算' if fm['low'] else '速度、落点与球路高度均为单机位估算')
    if fm['low']:label='横移与球速均为单机位估算'
    valid=len([q for q in rows if q['kmh'] is not None])
    return dict(title=s['title'],date=s['date'],players=s['players'],score=fm['score'],footage_credit=fm['source'] or '单机位估算',
        result=fm['result'],credit=fm['credit'] or f'{len(shots)} 拍中，有 {valid} 拍可估算球速。',round=fm['event'],source=label,
        automatic=True,size=[w,h],fps=F,first=0,last=min(n-1,fm['tail']),shots=shots,
        ball=ball,ball_xyz=[[int(t),*q] for t,q in fm['xyz'].items()],pose=poses[0],pose_far=poses[1],cuts=s['cuts'],interp=interp,
        pace_summary=True,pace_headline=fm['headline'],replays=fm['clips'],perspective_replay=fm['compare'],players_uv=fm['positions'],broadcast=fm)

def export(data,source,out,poster=None,progress=None):
    from render import render
    out=Path(out).resolve();source=Path(source).resolve()
    if out.exists() or (poster and Path(poster).exists()):raise FileExistsError('请使用新的文件名，保留已有结果。')
    out.parent.mkdir(parents=True,exist_ok=True)
    if poster:Path(poster).parent.mkdir(parents=True,exist_ok=True)
    result=scene_data(data,source)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work=Path(tmp)/'film.json'
        work.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
        tmpfile=Path(tmp)/'film.mp4'
        render(source,work,tmpfile,poster,progress=progress)
        tmpfile.replace(out)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('review',type=Path,help='Directory containing 复盘数据.json and 打开复盘.html')
    p.add_argument('--out',type=Path,required=True);p.add_argument('--source',type=Path);p.add_argument('--poster',type=Path)
    opt=p.parse_args()
    data=json.loads((opt.review/'复盘数据.json').read_text('utf-8-sig'))
    if opt.source:
        print(export(data,opt.source,opt.out,opt.poster))
    else:
        from rebuild import extract
        from autodraft import REPORT
        with tempfile.TemporaryDirectory()as tmp:
            media=Path(tmp)/'input.mp4'
            if not extract(opt.review/REPORT,media):raise ValueError('该报告未内嵌原片，请指定 --source。')
            print(export(data,media,opt.out,opt.poster))

"""Re-render a session from cached detections and user or agent shot corrections. No new model inference."""
from pathlib import Path
import argparse,base64,hashlib,json,tempfile,time,os,shutil
from autodraft import REPORT,digest,destination
from session import frame_info,report,table
from thumbnails import add_stills
from draft import encode
def extract(page,dest):
    # Deliberately parse just the fixed non-executable video tags. No HTML is executed.
    start=b'<script type="application/octet-stream" class="mediaPart">'
    end=b'</script>'
    with page.open('rb')as fp,dest.open('wb')as w:
        block=b''
        while True:
            z=fp.read(1024**2)
            if not z:break
            block+=z
            while True:
                k=block.find(start)
                if k<0:
                    block=block[-len(start):];break
                t=block.find(end,k+len(start))
                if t<0:
                    block=block[k:]
                    if len(block)>2*1024**2:raise ValueError('报告中的视频块长度异常。')
                    break
                w.write(base64.b64decode(block[k+len(start):t],validate=True))
                block=block[t+len(end):]
    return dest.stat().st_size>0
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('review',type=Path)
    p.add_argument('--corrections',type=Path)
    p.add_argument('--source',type=Path)
    p.add_argument('--tags',type=Path)
    p.add_argument('--report-only',action='store_true',help='Skip the independent MP4 and speed poster')
    p.add_argument('--out',type=Path,required=True)
    opt=p.parse_args()
    load=lambda p:json.loads(p.read_text('utf-8-sig'))
    src=opt.review.resolve()
    saved=load(src/'标注.json')
    tags=load(opt.tags) if opt.tags else saved
    if tags.get('bytes')!=saved['bytes'] or abs(tags['duration']-saved['duration'])>.4:raise ValueError('标注与视频不符')
    meta=tags.get('analysis',{})
    if 'sourceSize' not in meta:meta['sourceSize']=load(src/'review.json')['size']
    tags['analysis']=meta
    path=opt.corrections or src/'校对记录.json'
    edits=load(path) if opt.corrections or path.exists() else None
    if opt.source and (opt.source.stat().st_size!=tags['bytes'] or edits and edits.get('sha256') and edits['sha256']!=digest(opt.source)):
        raise ValueError('原片校验不符')
    if edits and edits.get('sha256') and not opt.source and saved['analysis'].get('sha256')!=edits['sha256']:raise ValueError('提供 --source 原片以核对 SHA-256。')
    session=frame_info(tags,edits)
    out,_=destination(src,opt.out,'',True)
    with tempfile.TemporaryDirectory(dir=out)as tmp:
        suffix=Path(tags['video']).suffix if not session['proxy'] else '.mp4'
        movie=Path(tmp)/('media'+(suffix if suffix.lower() in ('.mp4','.mov','.webm','.m4v')else '.mp4'))
        used=extract(src/REPORT,movie)
        if not used:
            if not opt.source:raise ValueError('此报告未内嵌视频，请用 --source 传入原片。')
            movie=opt.source
        add_stills(session,movie)
        report(out/REPORT,session,movie,used or movie.stat().st_size<=192*1024**2)
        (out/'逐拍.csv').write_text(table(session),encoding='utf-8-sig',newline='')
        (out/'复盘数据.json').write_text(encode({**session,'shots':[{k:v for k,v in r.items()if k!='still'}for r in session['shots']]}),encoding='utf8')
        (out/'标注.json').write_text(encode(tags),encoding='utf8')
        if edits:(out/'校对记录.json').write_text(encode(edits),encoding='utf8')
        if (src/'review.json').is_file():shutil.copyfile(src/'review.json',out/'review.json')
        if not opt.report_only:
            from downloads import finish_cli
            finish_cli(out/REPORT,movie)
    print(out/REPORT)
if __name__=='__main__':main()


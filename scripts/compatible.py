"""Portable media support and a diagnostic that requires no agent-specific SDK."""
from pathlib import Path
import os,sys,subprocess as sp,shutil
def check():
    import numpy as np,cv2 as cv,imageio_ffmpeg as ff
    from PIL import Image
    from models import FILES,read_model,model_path
    from autodraft import REV
    import session,autovision,auto_events,studio
    print('tennis-rally-review',REV,'| Python',sys.version.split()[0],'| OpenCV',cv.__version__,'| NumPy',np.__version__)
    for name in FILES:
        model=model_path(name)
        print('OK',model.name,len(read_model(model).getLayerNames()),'layers')
    print('FFmpeg',ff.get_ffmpeg_version())
    for name in ['upload.html','review.html','review.css','player.js','display.js','heat.js','court.js','stadium.js','broadcast.js','filmplayer.js','download.js','cinema.css']:
        assert (session.ASSETS/name).stat().st_size>200,name
    from render import font
    try:font(20,0)
    except (RuntimeError,OSError):print('MP4: install a Chinese font or set RALLY_FONT to a CJK font file.')
    else:print('OK  MP4 export  /  Chinese font')
    print('OK  compact + professional  /  top view + perspective  /  uploader  /  downloads')
def convert_video(src,out,n,f,cancel=None):
    import cv2 as cv,imageio_ffmpeg as ff
    exe=ff.get_ffmpeg_exe()
    args=[exe,'-nostdin','-v','error','-y','-i',str(src),'-map','0:v:0','-map','0:a:0?','-map_metadata','-1',
          '-vf','scale=1280:1280:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1',
          '-fps_mode','passthrough','-c:v','libx264','-pix_fmt','yuv420p','-threads','4','-preset','veryfast','-crf','21','-c:a','aac','-b:a','112k','-movflags','+faststart',str(out)]
    try:
        with sp.Popen(args,stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as p:
            while p.poll() is None:
                if cancel and cancel.is_set():p.terminate();p.wait();raise InterruptedError('分析已停止')
                try:p.wait(timeout=.45)
                except sp.TimeoutExpired:continue
        if p.returncode!=0 or not out.exists() or out.stat().st_size>256*1024**2:return False,False
        cap=cv.VideoCapture(str(out));ok=bool(cap.isOpened() and abs(cap.get(7)-n)<=1 and abs(cap.get(5)-f)<=max(.2,f*.003) and cap.read()[0]);cap.release()
        meta=sp.run([exe,'-hide_banner','-i',str(out)],stdout=sp.DEVNULL,stderr=sp.PIPE,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
        return ok,b'Audio:' in meta.stderr
    except InterruptedError:raise
    except OSError:return False,False


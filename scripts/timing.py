"""Map decoded video-frame indices and media element timestamps on a local constant-rate clip."""
from pathlib import Path
import re,shutil,subprocess

def first_pts(source):
    try:
        try:
            import imageio_ffmpeg
            ff=imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:ff=shutil.which('ffmpeg')
        if not ff:return 0.
        p=subprocess.run([ff,'-nostdin','-hide_banner','-i',str(Path(source).resolve()),'-an','-vf','showinfo','-frames:v','1','-f','null','-'],capture_output=True,timeout=12)
        m=re.search(rb'\bpts_time:([-+0-9.eE]+)',p.stderr)
        return max(0.,float(m[1])) if m else 0.
    except (ValueError,subprocess.TimeoutExpired,OSError):return 0.

def variable_rate(source,average,n):
    """Read compressed packet timestamps. Avoid converting a CFR or a quantised NTSC stream."""
    if n<20 or average<=0 or n/average>1200:return None
    import numpy as np
    import imageio_ffmpeg
    try:
        cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(source),
             '-map','0:v:0','-c:v','copy','-f','framecrc','-']
        data=subprocess.run(cmd,capture_output=True,timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        m=re.search(rb'#tb 0: (\d+)/(\d+)',data.stdout)
        if not m or data.returncode:return None
        times=np.array(sorted(int(row.split(b',')[2]) for row in data.stdout.splitlines() if row.startswith(b'0,')),float)
        if len(times)<20:return None
        times=(times-times[0])*(int(m[1])/int(m[2]))
        delta=np.diff(times);dt=np.median(delta)
        if dt<=0:return None
        # Fit a straight timestamp line before deciding there is clock drift.
        if np.percentile(np.abs(times-np.arange(len(times))/average),99)<.60*dt:return None
        deviation=times-np.linspace(0,times[-1],len(times))
        if np.percentile(np.abs(deviation),98)<.65*dt and abs(times[-1]-(len(times)-1)/average)<.65*dt:return None
        cadence=1/dt
        familiar=[24000/1001,24,25,30000/1001,30,48,50,60000/1001,60,90,100,120]
        nearest=min(familiar,key=lambda x:abs(cadence-x))
        if abs(nearest-cadence)<.04*cadence:cadence=nearest
        if not 5<=cadence<=240:return None
        return float(cadence)
    except (ValueError,subprocess.TimeoutExpired,OSError,ArithmeticError):return None

def normalise_timing(src,out,rate,cancel=None):
    """Write a local preview with a common time base for analysis, playback and export."""
    import imageio_ffmpeg
    import cv2 as cv
    exe=imageio_ffmpeg.get_ffmpeg_exe()
    vf=f'fps=fps={rate:.8f}:start_time=0,scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1'
    cmd=[exe,'-nostdin','-v','error','-n','-i',str(src),'-map','0:v:0','-map','0:a:0?',
         '-map_metadata','-1','-vf',vf,'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast',
         '-threads','4','-crf','17','-c:a','aac','-b:a','144k','-movflags','+faststart',str(out)]
    with subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as p:
        while p.poll() is None:
            if cancel and cancel.is_set():
                p.terminate();p.wait();raise InterruptedError('已停止时间校正。')
            try:p.wait(timeout=.3)
            except subprocess.TimeoutExpired:continue
    if p.returncode:raise ValueError('变帧率视频无法生成同步预览，请使用固定帧率视频。')
    cap=cv.VideoCapture(str(out))
    n=cap.get(7);f=cap.get(5);cap.release()
    if not n or abs(f-rate)>.05:raise ValueError('时间校正未成功。请使用固定帧率视频。')
    return n,f


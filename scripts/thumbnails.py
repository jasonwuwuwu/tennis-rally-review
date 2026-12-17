"""Read only impact stills in one forward pass through the selected video."""
import base64,cv2 as cv
def add_stills(session,source):
    shots={r['h']:r for r in session['shots']}
    if not shots:return
    w,h=session['extent'][2:]
    factor=min(1.0,800/max(w,h))
    cap=cv.VideoCapture(str(source));end=max(shots)
    if not cap.isOpened():return
    try:
        for t in range(end+1):
            if not cap.grab():break
            if t not in shots:continue
            ok,im=cap.retrieve()
            if not ok:continue
            im=cv.resize(im,(round(w*factor),round(h*factor)),interpolation=cv.INTER_AREA)
            ok,buf=cv.imencode('.jpg',im,[cv.IMWRITE_JPEG_QUALITY,88])
            if ok:shots[t]['still']=base64.b64encode(buf).decode('ascii')
    finally:cap.release()

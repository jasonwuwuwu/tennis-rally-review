"""Local model discovery and checksum verification. Never fetch weights on demand."""
from pathlib import Path
from functools import lru_cache
import hashlib,sys
FILES={'pose':('rtmpose-m.onnx','5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c'),
       'people':('yolox-nano.onnx','c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d')}
@lru_cache(None)
def model_path(target):
    name,sha=FILES[target]
    folder=Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
    path=folder/'models'/name
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
        raise ValueError(f'模型文件缺失或不完整，请完整解压离线包。{name}')
    return path
def read_model(path):
    # Some OpenCV windows builds use a narrow path API in the ONNX file importer.
    # The Python layer can read Unicode paths and hand off a binary buffer directly.
    import cv2 as cv
    import numpy as np
    return cv.dnn.readNetFromONNX(np.fromfile(path,dtype=np.uint8))
if __name__=='__main__':
    import cv2 as cv
    for key in FILES:
        p=model_path(key);net=read_model(p);print(p.name,'OK',len(net.getLayerNames()),'layers')


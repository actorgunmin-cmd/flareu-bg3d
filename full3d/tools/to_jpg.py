# JPEG copies for the polish pass: python -I tools/to_jpg.py src.png dst.jpg [width] [--over fg.png]
import sys, numpy as np, cv2
R=lambda p: cv2.imdecode(np.fromfile(p,np.uint8),cv2.IMREAD_UNCHANGED)
def f(x): return x.astype(np.float32)/(65535 if x.dtype==np.uint16 else 255)
a=f(R(sys.argv[1]))[...,:3]
if '--over' in sys.argv:
    g=f(R(sys.argv[sys.argv.index('--over')+1])); al=g[...,3:]; a=g[...,:3]*al+a*(1-al)
w=int(sys.argv[3]) if len(sys.argv)>3 and sys.argv[3].isdigit() else a.shape[1]
if w!=a.shape[1]: a=cv2.resize(a,(w,round(a.shape[0]*w/a.shape[1])),interpolation=cv2.INTER_AREA)
cv2.imencode('.jpg',np.clip(a*255+.5,0,255).astype(np.uint8),[1,96])[1].tofile(sys.argv[2])

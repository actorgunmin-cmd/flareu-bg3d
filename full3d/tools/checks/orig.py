# original plate (display through the comp LUT) next to the AE after-frame, cropped
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from lc import *
c,n=sys.argv[1],int(sys.argv[2]); x0,y0,w,h=map(int,sys.argv[3:7]); out=sys.argv[7]
x=frame(src(c),False,n)
O=(np.clip(disp(x[:,:3],c)[0].permute(1,2,0).cpu().numpy(),0,1)[...,::-1]*255).astype(np.uint8)[y0:y0+h,x0:x0+w]
import glob
L=[O]
for d in sys.argv[8:]:
    p=os.path.join(ROOT,'ae_check',d,'after_%s_%04d.png'%(c,n))
    if os.path.exists(p): L.append((cv2.imdecode(np.fromfile(p,np.uint8),-1)[...,:3]/257).astype(np.uint8)[y0:y0+h,x0:x0+w])
im=np.hstack(L) if w<h else np.vstack(L)
cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,90])[1].tofile(out)

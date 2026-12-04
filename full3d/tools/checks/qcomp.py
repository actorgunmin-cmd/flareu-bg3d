# quick comp for spotting: despilled key (display) over the DOF plate, crop, several frames
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from spill import *
c=sys.argv[1]; F=[int(v) for v in sys.argv[2].split(',')]; x0,y0,w,h=map(int,sys.argv[3:7]); out=sys.argv[7]; plate=sys.argv[8]
B=cv2.imdecode(np.fromfile(os.path.join(ROOT,'AF','BG_3D',plate),np.uint8),-1)[...,:3].astype(np.float32)/65535
T=[]
for n in F:
    x=frame(fix(c),True,n); a=x[:,3:]; D,_,_=despill(x[:,:3],a,c,n)
    d=np.clip(disp(D,c)[0].permute(1,2,0).cpu().numpy(),0,1)[...,::-1]; al=a[0,0].cpu().numpy()[...,None]
    im=(d*al+B*(1-al))[y0:y0+h,x0:x0+w]
    t=cv2.resize((im*255).astype(np.uint8),(640,int(640*h/w)),interpolation=cv2.INTER_AREA); cv2.putText(t,'%s f%d'%(c,n),(8,26),0,.8,(255,255,255),2); T.append(t)
while len(T)%4: T.append(np.zeros_like(T[0]))
cv2.imencode('.jpg',np.vstack([np.hstack(T[i:i+4]) for i in range(0,len(T),4)]),[cv2.IMWRITE_JPEG_QUALITY,88])[1].tofile(out)

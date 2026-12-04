# contact sheet: key | despilled, with the keep zones drawn (hat red, mint cyan, pink magenta)
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from spill import *
c=sys.argv[1]; F=[int(v) for v in sys.argv[2].split(',')]; out=sys.argv[3]
T=[]
for n in F:
    x=frame(fix(c),True,n); a=x[:,3:]; K=x[:,:3]
    D,q,P=despill(K,a,c,n)
    zh,zm,zp=zone(c,n,a)
    r=lambda X:(np.clip(disp(X,c)[0].permute(1,2,0).cpu().numpy(),0,1)[...,::-1]*255).astype(np.uint8)
    A,B=np.ascontiguousarray(r(K*a)),np.ascontiguousarray(r(D*a))
    for m,col in ((zh,(0,0,255)),(zm,(255,255,0)),(zp,(255,0,255))):
        mm=(m[0,0].cpu().numpy()>.5).astype(np.uint8)
        cs,_=cv2.findContours(mm,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(A,cs,-1,col,8)
    s=lambda I:cv2.resize(I,(960,540),interpolation=cv2.INTER_AREA)
    t=np.hstack([s(A),s(B)]); cv2.putText(t,'%s f%d'%(c,n),(10,40),0,1.2,(255,255,255),3); T.append(t)
im=np.vstack(T); cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,85])[1].tofile(out); print(im.shape)

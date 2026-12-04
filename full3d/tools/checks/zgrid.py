# key with keep zones (hat red, mint cyan, pink magenta) and a 250 px grid, 4 per row, to place zone keyframes
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from spill import *
c=sys.argv[1]; F=[int(v) for v in sys.argv[2].split(',')]; out=sys.argv[3]
T=[]
for n in F:
    x=frame(fix(c),True,n); a=x[:,3:]; K=x[:,:3]
    zh,zm,zp=zone(c,n,a)
    A=np.ascontiguousarray((np.clip(disp(K*a,c)[0].permute(1,2,0).cpu().numpy(),0,1)[...,::-1]*255).astype(np.uint8))
    for v in range(0,3840,250): cv2.line(A,(v,0),(v,2159),(90,90,90),2); cv2.putText(A,str(v),(v+4,2150),0,1.4,(200,200,200),3)
    for v in range(0,2160,250): cv2.line(A,(0,v),(3839,v),(90,90,90),2); cv2.putText(A,str(v),(4,v-6),0,1.4,(200,200,200),3)
    for m,col in ((zh,(0,0,255)),(zm,(255,255,0)),(zp,(255,0,255))):
        mm=(m[0,0].cpu().numpy()>.5).astype(np.uint8)
        cs,_=cv2.findContours(mm,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(A,cs,-1,col,10)
    t=cv2.resize(A,(960,540),interpolation=cv2.INTER_AREA); cv2.putText(t,'f%d'%n,(860,40),0,1.2,(255,255,255),3); T.append(t)
while len(T)%4: T.append(np.zeros_like(T[0]))
im=np.vstack([np.hstack(T[i:i+4]) for i in range(0,len(T),4)]); cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,85])[1].tofile(out); print(im.shape)

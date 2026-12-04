# patch colours, reference vs render: python -I tools/patches.py ref img W name:x,y ...
import sys,numpy as np,cv2
R=lambda p: cv2.imdecode(np.fromfile(p,np.uint8),cv2.IMREAD_COLOR)[:,:,::-1].astype(float)
ref,img,W=R(sys.argv[1]),R(sys.argv[2]),float(sys.argv[3])
lin=lambda c:((c/255+.055)/1.055)**2.4
def m(a,x,y,r=10):
    k=a.shape[1]/W; x,y,r=int(x*k),int(y*k),max(2,int(r*k)); return np.median(a[y-r:y+r,x-r:x+r].reshape(-1,3),axis=0)
for t in sys.argv[4:]:
    n,p=t.split(":"); x,y=map(float,p.split(",")); a,b=m(ref,x,y),m(img,x,y)
    print("%-12s ref %s  mine %s  albedo x %s"%(n,a.astype(int),b.astype(int),np.round(lin(a)/lin(np.maximum(b,1)),2)))

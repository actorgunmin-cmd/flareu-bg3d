# grid crops: python -I tools/gridcrop.py img out_prefix space_w cols rows
import sys, numpy as np, cv2
a=cv2.imdecode(np.fromfile(sys.argv[1],np.uint8),cv2.IMREAD_COLOR); W=int(sys.argv[3]); cols,rows=int(sys.argv[4]),int(sys.argv[5])
h,w=a.shape[:2]; k=w/W
step=100 if len(sys.argv)<7 else int(sys.argv[6])
for x in range(0,W+1,step):
    X=int(x*k); cv2.line(a,(X,0),(X,h),(0,0,255),1)
for y in range(0,int(h/k)+1,step):
    Y=int(y*k); cv2.line(a,(0,Y),(w,Y),(0,0,255),1)
for x in range(0,W+1,step):
    for y in range(0,int(h/k)+1,step):
        cv2.putText(a,"%d,%d"%(x,y),(int(x*k)+3,int(y*k)+14),cv2.FONT_HERSHEY_SIMPLEX,0.42,(255,0,255),1,cv2.LINE_AA)
for r in range(rows):
    for c in range(cols):
        q=a[h*r//rows:h*(r+1)//rows, w*c//cols:w*(c+1)//cols]
        cv2.imencode('.png',q)[1].tofile("%s_%d%d.png"%(sys.argv[2],r,c))

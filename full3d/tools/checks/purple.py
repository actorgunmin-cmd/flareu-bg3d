# where does the despill push cloth or skin to lavender / magenta? count per frame, every 3rd frame, all shots
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from spill import *
NF=dict(E01=60,E02=67,E03=101,E04=96,E05=125,E06=48,E07=18,E08=102,E09=57,E10=45,E11=42,E12=68,G01=61,G02=63,G03=43,G04=49,G05=84,G06=82,G07=69,G08=99,H01=61,H02=159)
codes=sys.argv[1].split(',') if len(sys.argv)>1 else list(NF)
for c in codes:
    best=[]
    for n in range(0,NF[c],3):
        x=frame(fix(c),True,n); a=x[:,3:]; K=x[:,:3]
        D,_,_=despill(K,a,c,n)
        d=disp(D,c)[0]; k=disp(K,c)[0]
        m=(a[0,0]>.5)
        # lavender after, but not before (the despill made it)
        lav=m&(d[2]>d[1]+.04)&(d[0]>d[1]+.02)&~((k[2]>k[1]+.04)&(k[0]>k[1]+.02))
        cnt=int(lav.sum())
        if cnt:
            ys,xs=torch.nonzero(lav,as_tuple=True); best.append((cnt,n,int(xs.float().median()),int(ys.float().median())))
    best.sort(reverse=True)
    print(c,'frames with new lavender:',len(best),'top:',best[:4],flush=True)

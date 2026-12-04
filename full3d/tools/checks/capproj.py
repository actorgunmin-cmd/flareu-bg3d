import json, math, numpy as np
pr=json.load(open('project.json',encoding='utf-8')); bk,cH=pr['block'],pr['cameras']['H01']
W,H,F,h,P=2400,1350,2827.3*.625,1.1047,math.radians(2.7408)
FW=np.array([0,math.cos(P),math.sin(P)]); UP=np.array([0,-math.sin(P),math.cos(P)]); RT=np.array([1,0,0]); POS=np.array([0,0,h])
def ray(x,y): return FW+RT*((x-W/2)/F)-UP*((y-H/2)/F)
def floor_pt(x,y): d=ray(x,y); return POS+d*(-POS[2]/d[2])
def proj(p):
    d=np.array(p)-POS; z=d@FW
    return np.array([W/2+F*(d@RT)/z, H/2-F*(d@UP)/z])*1.6      # 4K px
rot=math.pi/2-cH['yaw']
def b2s(x,y):
    dx,dy=x-cH['pos'][0],y-cH['pos'][1]; return np.array([math.cos(rot)*dx-math.sin(rot)*dy, math.sin(rot)*dx+math.cos(rot)*dy,0])
def cap(K,ang,sx,sy,ov,z,wall):
    a=math.radians(ang); u=np.array([math.cos(a),math.sin(a),0]); v=np.array([-math.sin(a),math.cos(a),0])
    cen=K+u*sx/2+v*sy/2
    out={}
    for nm,dx in (('outer',0),('inner',wall)):
        X,Y=sx/2+ov-dx,sy/2+ov-dx
        out[nm]=[proj(cen+u*s1*X+v*s2*Y+np.array([0,0,z])) for s1,s2 in ((-1,-1),(1,-1),(1,1),(-1,1))]
    return out
def show(t,c):
    print(t)
    for k,v in c.items(): print(' ',k,' '.join('(%.0f,%.0f)'%tuple(p) for p in v))
K=floor_pt(1197,1322)
show('CG H01 now (K ref, 1.22x1.28, top 1.0, ov .099, wall .2)',cap(K,math.degrees(rot),1.22,1.28,bk['overhang'],1.0,.2))
Km=b2s(0,0)
show('measured block',cap(Km,math.degrees(rot),bk['a'],bk['b'],bk['overhang'],bk['body_h']+bk['cap_t'],.2))
print('K now',K,'K measured',Km)

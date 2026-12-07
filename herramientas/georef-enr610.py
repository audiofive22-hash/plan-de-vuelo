import numpy as np
top={-59.5:428.6,-59.0:690.9,-58.5:953.2,-58.0:1215.3,-57.5:1477.4,-57.0:1739.7}
bot={-59.5:458.4,-59.0:714.7,-58.5:971.0,-58.0:1227.3,-57.5:1483.4,-57.0:1739.7}
YT,YB=65.9,1300.1
left={-34.0:161.6,-34.5:476.0,-35.0:790.4,-35.5:1105.1}
right={-34.0:144.1,-34.5:458.5,-35.0:772.9,-35.5:1087.3}
XL,XR=357,1862
P=[];G=[]
for lo in top:
    for la in left:
        # meridiano: x = xt + (y-YT)*(xb-xt)/(YB-YT); paralelo: y = yl + (x-XL)*(yr-yl)/(XR-XL)
        xt,xb=top[lo],bot[lo]; yl,yr=left[la],right[la]
        km=(xb-xt)/(YB-YT); kp=(yr-yl)/(XR-XL)
        # resolver
        y=(yl+(xt-km*YT-XL)*kp)/(1-km*kp); x=xt+(y-YT)*km
        P.append((x,y));G.append((lo,la))
P=np.array(P);G=np.array(G)
def feats(x,y): return np.stack([np.ones_like(x),x,y,x*x,x*y,y*y],1)
A=feats(P[:,0],P[:,1]); clo,_,_,_=np.linalg.lstsq(A,G[:,0],rcond=None); cla,_,_,_=np.linalg.lstsq(A,G[:,1],rcond=None)
res=np.c_[A@clo-G[:,0],A@cla-G[:,1]]; 
def toll(x,y):
    f=feats(np.array([x]),np.array([y])); return float((f@cla)[0]),float((f@clo)[0])
if __name__=='__main__':
    print('residuo max (NM):',np.abs(res).max()*60)
    for n,(x,y),(la,lo) in [('EZE VOR',(942.5,667.5),(-(34+49/60+27/3600),-(58+32/60+7/3600))),('PTA VOR',(1277.5,758.5),(-(34+58/60+33/3600),-(57+53/60+54/3600)))]:
        a,o=toll(x,y); import math
        dn=(a-la)*60; de=(o-lo)*60*math.cos(math.radians(la)); print(n,'error NM: %.2f N, %.2f E'%(dn,de))

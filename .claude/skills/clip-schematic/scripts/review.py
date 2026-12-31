"""Labelled frames for reading positions by eye against the measured pitch.
usage: python3 review.py WORKDIR OUT.jpg T [T2 ...] [grid]
Each detected person is boxed with team initial, track id and pitch metres. Red rulers give the clip's own pixels,
so anyone missed can be read off and put in places.txt for place.py. "grid" also draws the pitch lines."""
import sys
from cam import *
WD,OUT=sys.argv[1:3]; TS=[float(t) for t in sys.argv[3:] if t!='grid']; S,cam,C,W,L,Q,A40=load(WD); K=cam.k; P=json.load(open(os.path.join(WD,'people.json'))); cap=cv2.VideoCapture(S['video']); I=[]; sc=max(1,2.2/K); COL=[(0,255,255),(255,0,255),(0,140,255),(255,160,0)]; names=[]
for t in TS:
    i=min(round(t*S['fps']),S['frames']-1)
    if np.isnan(Q[i,0]): print('%.2fs is not in a measured shot: skipped'%t); continue
    cap.set(cv2.CAP_PROP_POS_FRAMES,i); f=cap.read()[1]; G=cam.G(Q[i],C)
    if 'grid' in sys.argv: draw(f,G,W,L,A40)
    e=pj(G,[[x,W] for x in (20,45,65,90)])[:,1]; top=int(np.clip(e.min()-25*K,0,cam.h*.6)); im=cv2.resize(f[top:],None,fx=sc,fy=sc,interpolation=cv2.INTER_CUBIC)
    for d in P[i]:
        if d['team'] not in names: names.append(d['team'])
        c=COL[names.index(d['team'])%4]; x0,y0,x1,y1=[v*sc for v in d['b']]; y0-=top*sc; y1-=top*sc
        cv2.rectangle(im,(int(x0),int(y0)),(int(x1),int(y1)),c,1); cv2.putText(im,'%s%d'%(d['team'][0],d['id']),(int(x0)-4,int(y0)-3),0,.5,c,1,16); cv2.putText(im,'%.0f,%.0f'%tuple(d['p']),(int(x0)-8,int(y1)+12),0,.4,(255,255,255),1,16)
    st=50 if K<1.5 else 100
    for X in range(0,cam.w,st): cv2.line(im,(int(X*sc),0),(int(X*sc),7),(0,0,255),2); cv2.putText(im,str(X),(int(X*sc)+3,12),0,.4,(0,0,255),1,16)
    for Y in range((top//st+1)*st,cam.h,st): cv2.line(im,(0,int((Y-top)*sc)),(9,int((Y-top)*sc)),(0,0,255),2); cv2.putText(im,str(Y),(11,int((Y-top)*sc)+4),0,.4,(0,0,255),1,16)
    cv2.putText(im,'%.2fs'%t,(8,im.shape[0]-10),0,.9,(0,0,255),2); I.append(im)
if I: cv2.imwrite(OUT,np.vstack(I)); print(OUT)

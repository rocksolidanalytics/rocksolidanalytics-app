"""Per-frame correction: snaps the fitted pitch onto the painted lines in every frame, removing the
drift that builds up over long pans and zooms. Run after calib.py (and track.py if you can, so
players are masked out of the line search).
usage: python3 refine.py WORKDIR [CHECK_FRAMES e.g. 60,270,400,600]
Writes WORKDIR/Gs.npy (pitch -> image, per frame) and refined_<frame>.jpg overlays to look at.
Any arcs in landmarks.json (40m arc, D) are snapped to as well: they hold the fit when few lines show.
Starts at the reference frame and walks both ways, so the calibration there must be good."""
import sys,os,json,cv2,numpy as np
from scipy.optimize import least_squares
WD=sys.argv[1]; meta=json.load(open(os.path.join(WD,'meta.json'))); W_,H_=meta['w'],meta['h']
H=np.load(os.path.join(WD,'H.npy')); G=np.load(os.path.join(WD,'G.npy')); LM=json.load(open(os.path.join(WD,'landmarks.json')))
L,W=LM['length'],LM['width']; REF=meta['ref']
T=json.load(open(os.path.join(WD,'tracks.json'))) if os.path.exists(os.path.join(WD,'tracks.json')) else None
cap=cv2.VideoCapture(meta['video']); fr=[]
while True:
    ok,f=cap.read()
    if not ok: break
    fr.append(f)
segs=[((0,0),(L,0)),((0,W),(L,W)),((0,0),(0,W)),((L,0),(L,W))]+[((x,0),(x,W)) for x in [13,20,45,65,L/2,L-65,L-45,L-20,L-13]]
S=[]; arcs=[]
for a,b in segs:
    n=int(np.hypot(b[0]-a[0],b[1]-a[1])/0.5); S+=[[a[0]+(b[0]-a[0])*s,a[1]+(b[1]-a[1])*s] for s in np.linspace(0,1,n)]
for name in sorted({a['arc'] for a in LM.get('arcs',[])}):
    c,r=dict([('40m',(0,40)),('D',(20,13))])[name]; t=np.linspace(-np.pi/2,np.pi/2,int(np.pi*r/0.5))
    q=np.c_[c+r*np.cos(t),W/2+r*np.sin(t)]; q=q[(q[:,1]>=0)&(q[:,1]<=W)].tolist(); S+=q; arcs+=list(zip(q[:-1:4],q[4::4]))
S=np.c_[np.array(S),np.ones(len(S))]
def dist_to_white(i):
    f=fr[i].astype(np.float32); g=f.mean(2)-0.5*np.abs(f[:,:,1]-f[:,:,2])
    m=((g-cv2.blur(g,(15,15)))>7).astype(np.uint8)
    grass=((f[:,:,1]>f[:,:,2]+8)&(f[:,:,1]>f[:,:,0])).astype(np.uint8); m[cv2.dilate(grass,np.ones((9,9)))==0]=0
    if T and i<len(T):
        for d in T[i]:
            x1,y1,x2,y2=map(int,d['b']); m[max(y1-3,0):y2+3,max(x1-3,0):x2+3]=0
    for x0,y0,x1,y1 in meta.get('masks',[]): m[y0:y1,x0:x1]=0
    return cv2.distanceTransform(1-m,cv2.DIST_L2,3)
TAU=8.0; SC=np.array([300,300,1,300,300,1,3e5,3e5])
def resid(c,G0,D,lam=0.05):
    Gi=(np.eye(3)+np.append(c,0).reshape(3,3))@G0; X=(Gi@S.T).T; X=X[X[:,2]>0]; X=X[:,:2]/X[:,2:]
    X=X[(X[:,0]>2)&(X[:,0]<W_-3)&(X[:,1]>2)&(X[:,1]<H_-3)]
    out=np.zeros(1500)
    if len(X)>=20:
        d=cv2.remap(D,X[:,0].astype(np.float32).reshape(1,-1),X[:,1].astype(np.float32).reshape(1,-1),cv2.INTER_LINEAR).ravel()
        r=np.minimum(d,TAU); k=min(len(r),1500); out[:k]=r[np.linspace(0,len(r)-1,k).astype(int)]/np.sqrt(k/400)
    return np.r_[out,lam*c*SC]
Gs=[None]*len(fr)
def step(i,G0):
    s=least_squares(resid,np.zeros(8),args=(G0,dist_to_white(i)),x_scale=1/SC,max_nfev=300)
    Gi=(np.eye(3)+np.append(s.x,0).reshape(3,3))@G0; return Gi/Gi[2,2]
Gs[REF]=step(REF,np.linalg.inv(H[REF])@G)
for i in range(REF+1,len(fr)): Gs[i]=step(i,np.linalg.inv(H[i])@H[i-1]@Gs[i-1])
for i in range(REF-1,-1,-1): Gs[i]=step(i,np.linalg.inv(H[i])@H[i+1]@Gs[i+1])
np.save(os.path.join(WD,'Gs.npy'),np.array(Gs))
chk=[int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else LM.get('check',[REF])
for i in chk:
    f=fr[i].copy()
    for a,b in segs+arcs:
        pts=np.c_[np.linspace(a,b,40),np.ones(40)]; x=(Gs[i]@pts.T).T; ok=x[:,2]>0; q=(x[ok,:2]/x[ok,2:])
        for p,r in zip(q[:-1],q[1:]):
            if max(abs(p).max(),abs(r).max())<5000: cv2.line(f,tuple(map(int,p)),tuple(map(int,r)),(255,0,255),1,cv2.LINE_AA)
    cv2.imwrite(os.path.join(WD,'refined_%d.jpg'%i),f)
print('wrote Gs.npy and refined overlays for frames',chk)

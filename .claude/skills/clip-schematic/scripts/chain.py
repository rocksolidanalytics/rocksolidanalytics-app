"""Camera motion: homography from every frame to one reference frame (handles pan and zoom).
usage: python3 chain.py VIDEO WORKDIR REF_FRAME [mask=x0,y0,x1,y1 ...]
Writes WORKDIR/H.npy (N x 3 x 3, frame i -> reference frame) and WORKDIR/meta.json.
mask= boxes are ignored when matching (score bugs, timers, logos burned into the picture)."""
import sys,json,os,cv2,numpy as np
V,WD,REF=sys.argv[1],sys.argv[2],int(sys.argv[3]); os.makedirs(WD,exist_ok=True)
masks=[tuple(map(int,a.split('=',1)[1].split(','))) for a in sys.argv[4:] if a.startswith('mask=')]
cap=cv2.VideoCapture(V); fps=cap.get(cv2.CAP_PROP_FPS); fr=[]
while True:
    ok,f=cap.read()
    if not ok: break
    fr.append(f)
N=len(fr); h,w=fr[0].shape[:2]
sift=cv2.SIFT_create(2000); fl=cv2.FlannBasedMatcher(dict(algorithm=1,trees=4),dict(checks=40))
def feats(f):
    g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY); m=np.full(g.shape,255,np.uint8)
    for x0,y0,x1,y1 in masks: m[y0:y1,x0:x1]=0
    return sift.detectAndCompute(g,m)
K=[feats(f) for f in fr]
def pairH(a,b):
    (ka,da),(kb,db)=K[a],K[b]
    mm=fl.knnMatch(da,db,k=2); good=[m for m,n in mm if m.distance<0.7*n.distance]
    pa=np.float32([ka[m.queryIdx].pt for m in good]); pb=np.float32([kb[m.trainIdx].pt for m in good])
    H,inl=cv2.findHomography(pa,pb,cv2.RANSAC,2.0); return H,int(inl.sum())
H=[None]*N; H[REF]=np.eye(3); worst=(10**9,-1)
for i in range(REF+1,N):
    hh,n=pairH(i,i-1); H[i]=H[i-1]@hh; worst=min(worst,(n,i))
for i in range(REF-1,-1,-1):
    hh,n=pairH(i,i+1); H[i]=H[i+1]@hh; worst=min(worst,(n,i))
np.save(os.path.join(WD,'H.npy'),np.array(H))
json.dump(dict(video=os.path.abspath(V),fps=fps,frames=N,w=w,h=h,ref=REF,masks=masks),open(os.path.join(WD,'meta.json'),'w'))
print('frames',N,'fps %.3f'%fps,'weakest link: %d inliers at frame %d (under ~40 means a cut or blur: check it)'%worst)

"""Split a clip with cuts (TV coverage, highlights) into shots.
usage: python3 shots.py VIDEO WORKDIR [mask=x0,y0,x1,y1 ...]
Writes WORKDIR/shots.json and WORKDIR/shots.jpg (first, middle and last frame of every shot).
Then edit shots.json: set "use": false on close-ups, replays and crowd shots, so only live wide shots
are measured. mask= boxes cover score bugs and channel logos. Frame numbers are those of VIDEO."""
import sys,json,os,cv2,numpy as np
V,WD=sys.argv[1:3]; os.makedirs(WD,exist_ok=True); masks=[list(map(int,a[5:].split(','))) for a in sys.argv[3:] if a.startswith('mask=')]
cap=cv2.VideoCapture(V); fps=cap.get(cv2.CAP_PROP_FPS); p=None; D=[]; G=[]; n=0
while True:
    ok,f=cap.read()
    if not ok: break
    h,w=f.shape[:2]; s=cv2.resize(f,(212,120),interpolation=cv2.INTER_AREA)
    H=cv2.calcHist([cv2.cvtColor(s,cv2.COLOR_BGR2HSV)],[0,1,2],None,[12,6,6],[0,180,0,256,0,256]); H/=H.sum()
    g=cv2.cvtColor(s,cv2.COLOR_BGR2GRAY).astype(np.float32)
    D.append((0,0) if p is None else (float(np.abs(H-p[0]).sum()),float(np.abs(g-p[1]).mean()))); p=(H,g); G.append(g.astype(np.uint8)); n+=1
def same(i,j):   # do the two frames show one moving picture? track points from one to the other and back
    if np.corrcoef(cv2.blur(G[i],(9,9)).ravel(),cv2.blur(G[j],(9,9)).ravel())[0,1]>.98: return True
    a,b=cv2.resize(G[i],None,fx=2,fy=2),cv2.resize(G[j],None,fx=2,fy=2); q=cv2.goodFeaturesToTrack(a,250,.01,6)
    if q is None or len(q)<15: return False
    k=dict(winSize=(25,25),maxLevel=4); r,s1,_=cv2.calcOpticalFlowPyrLK(a,b,q,None,**k); u,s2,_=cv2.calcOpticalFlowPyrLK(b,a,r,None,**k)
    return float(((np.hypot(*(u-q)[:,0].T)<1)&(s1.ravel()==1)&(s2.ravel()==1)).mean())>.35
D=np.array(D); cuts=[]
for i in range(1,n):
    # a cut is a jump far above what the neighbouring frames do; a fast pan is high for many frames in a row
    nb=np.r_[D[max(1,i-6):i],D[i+1:i+7]]; r=np.median(nb,0) if len(nb) else np.zeros(2)
    if ((D[i,0]>.35 and D[i,0]>3*r[0]) or (D[i,1]>18 and D[i,1]>2.5*r[1])) and not same(i-1,i):
        v=float(D[i,0]*50+D[i,1])   # false alarms cluster round a real cut: within 6 frames keep the biggest jump
        if cuts and i-cuts[-1][0]<6: cuts[-1]=max(cuts[-1],(i,v),key=lambda c:c[1])
        else: cuts.append((i,v))
cuts=[c[0] for c in cuts]
E=[0]+cuts+[n]; S=[dict(n=k+1,a=a,b=b-1,t0=round(a/fps,2),t1=round(b/fps,2),use=True) for k,(a,b) in enumerate(zip(E[:-1],E[1:]))]
json.dump(dict(video=os.path.abspath(V),fps=fps,frames=n,w=w,h=h,masks=masks,shots=S),open(os.path.join(WD,'shots.json'),'w'),indent=1)
rows=[]
for s in S:
    r=[]
    for i in (s['a'],(s['a']+s['b'])//2,s['b']):
        cap.set(cv2.CAP_PROP_POS_FRAMES,i); ok,f=cap.read(); f=cv2.resize(f if ok else np.zeros((h,w,3),np.uint8),(400,int(400*h/w)))
        cv2.putText(f,'shot %d  f%d  %.1fs'%(s['n'],i,i/fps),(6,f.shape[0]-8),0,.55,(0,255,255),2); r.append(f)
    rows.append(np.hstack(r))
cv2.imwrite(os.path.join(WD,'shots.jpg'),np.vstack(rows))
for s in S: print('shot %d: frames %d-%d, %.2f-%.2fs'%(s['n'],s['a'],s['b'],s['t0'],s['t1']))

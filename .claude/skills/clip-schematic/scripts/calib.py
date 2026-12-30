"""Fit the pitch to the picture from landmarks you read off the frames.
usage: python3 calib.py WORKDIR LANDMARKS.json
LANDMARKS.json:
{ "length": 145, "width": 88,
  "points": [ {"frame": 390, "px": [42,256], "pitch": [0, 47.25], "what": "far post base"} ],
  "lines":  [ {"frame": 360, "px": [[x,y],[x,y],[x,y]], "x": 45, "what": "45m line"},
              {"frame": 360, "px": [[x,y],[x,y]], "y": 0, "what": "camera-side sideline"} ],
  "check":  [0, 200, 400] }
Pitch metres: x out from the goal line of the end shown on the map, y from the camera-side sideline.
Only ground points (post bases, flag bases, line ends, line crossings). Points can come from any
frame: chain.py carries them to the reference frame. Needs at least 4 points; lines add strength.
Writes WORKDIR/G.npy (pitch -> reference image) and WORKDIR/check_<frame>.jpg overlays to look at."""
import sys,json,os,cv2,numpy as np
from scipy.optimize import least_squares
WD=sys.argv[1]; LM=json.load(open(sys.argv[2])); meta=json.load(open(os.path.join(WD,'meta.json')))
H=np.load(os.path.join(WD,'H.npy')); L,W=LM['length'],LM['width']
P=LM.get('points',[]); Ls=LM.get('lines',[])
assert len(P)>=4,'need at least 4 ground points'
def toref(i,px): return cv2.perspectiveTransform(np.float32(px).reshape(-1,1,2),H[i]).reshape(-1,2)
src=np.float32([p['pitch'] for p in P]); dst=np.vstack([toref(p['frame'],[p['px']]) for p in P]).astype(np.float32)
G0,_=cv2.findHomography(src,dst,0); G0/=G0[2,2]
def Gm(q): return np.append(q,1).reshape(3,3)
def proj(G,i,X):
    M=np.linalg.inv(H[i])@G; x=(M@np.c_[np.asarray(X,float),np.ones(len(X))].T).T; return x[:,:2]/x[:,2:]
def resid(q):
    G=Gm(q); r=[]
    for p in P: r+=list((proj(G,p['frame'],[p['pitch']])[0]-p['px']))
    for l in Ls:
        A=[[l['x'],0],[l['x'],W]] if 'x' in l else [[0,l['y']],[L,l['y']]]
        a,b=proj(G,l['frame'],A); d=b-a; n=np.array([-d[1],d[0]])/np.linalg.norm(d)
        r+=[float((np.array(q2)-a)@n) for q2 in l['px']]
    return np.array(r)
s=least_squares(resid,G0.ravel()[:8],loss='soft_l1',f_scale=3,x_scale='jac',max_nfev=5000); G=Gm(s.x)
np.save(os.path.join(WD,'G.npy'),G); r=resid(s.x); k=0
print('landmark errors in pixels (over ~8 px means a misread landmark or a wrong line identity):')
for p in P: print('  %-28s %5.1f'%(p.get('what','point'),np.hypot(*r[k:k+2]))); k+=2
for l in Ls: n=len(l['px']); print('  %-28s %5.1f (rms)'%(l.get('what','line'),np.sqrt(np.mean(r[k:k+n]**2)))); k+=n
print('overall rms %.1f px'%np.sqrt(np.mean(r**2)))
def draw(i,f):
    G=Gm(s.x); segs=[]
    for x in (0,13,20,45,65,L/2,L-65,L-45,L-20,L-13,L): segs.append([[x,0],[x,W]])
    segs+= [[[0,0],[L,0]],[[0,W],[L,W]]]
    for e in (0,L):
        sg=1 if e==0 else -1
        for dep,hw in ((4.5,7),(13,9.5)):
            segs+=[[[e,W/2-hw],[e+sg*dep,W/2-hw]],[[e+sg*dep,W/2-hw],[e+sg*dep,W/2+hw]],[[e+sg*dep,W/2+hw],[e,W/2+hw]]]
        arc=[[e+sg*(20+13*np.sin(a)),W/2+13*np.cos(a)] for a in np.linspace(0,np.pi,25)]
        segs+=[[arc[j],arc[j+1]] for j in range(24)]
    for sgm in segs:
        pts=np.linspace(sgm[0],sgm[1],30); M=np.linalg.inv(H[i])@G; x=(M@np.c_[pts,np.ones(30)].T).T
        ok=x[:,2]>0; q=(x[ok,:2]/x[ok,2:]).astype(int)
        for a,b in zip(q[:-1],q[1:]):
            if max(abs(a).max(),abs(b).max())<5000: cv2.line(f,tuple(map(int,a)),tuple(map(int,b)),(255,0,255),1,cv2.LINE_AA)
    for p in P:
        if p['frame']==i: cv2.circle(f,tuple(map(int,p['px'])),5,(0,255,255),1)
    return f
cap=cv2.VideoCapture(meta['video'])
for i in LM.get('check',[meta['ref']]):
    cap.set(cv2.CAP_PROP_POS_FRAMES,i); ok,f=cap.read()
    if ok: cv2.imwrite(os.path.join(WD,'check_%d.jpg'%i),draw(i,f))
print('wrote check images:',LM.get('check',[meta['ref']]))

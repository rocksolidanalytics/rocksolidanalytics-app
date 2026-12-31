"""Fit the pitch to the picture from landmarks you read off the frames.
usage: python3 calib.py WORKDIR LANDMARKS.json
LANDMARKS.json:
{ "length": 145, "width": 88,
  "points": [ {"frame": 390, "px": [42,256], "pitch": [0, 47.25], "what": "far post base"} ],
  "lines":  [ {"frame": 360, "px": [[x,y],[x,y],[x,y]], "x": 45, "what": "45m line"},
              {"frame": 360, "px": [[x,y],[x,y]], "y": 0, "what": "camera-side sideline"} ],
  "arcs":   [ {"frame": 360, "px": [[x,y],[x,y],[x,y]], "arc": "40m", "what": "40m arc"},
              {"frame": 360, "px": [[x,y],[x,y],[x,y]], "arc": "D", "what": "D"} ],
  "fit_width": true,
  "check":  [0, 200, 400] }
Pitch metres: x out from the goal line of the end shown on the map, y from the camera-side sideline.
Only ground points (post bases, flag bases, line ends, line crossings). Points can come from any
frame: chain.py carries them to the reference frame. Needs at least 4 points; lines add strength.
Arcs (optional) are points read along the painted 40m arc or the D of the end shown. Both have a
fixed radius and are centred on the goal, so they give true scale. refine.py then snaps to them too.
fit_width (optional) solves the pitch width, starting from "width". It needs an arc and a sideline
(y 0 or y = width) in the landmarks. The solved width is written back to LANDMARKS.json, with every
y moved to match: 0 and width stay on the sidelines, anything else keeps its distance from the goal centre.
Writes WORKDIR/G.npy (pitch -> reference image) and WORKDIR/check_<frame>.jpg overlays to look at."""
import sys,json,os,cv2,numpy as np
from scipy.optimize import least_squares
WD=sys.argv[1]; LM=json.load(open(sys.argv[2])); meta=json.load(open(os.path.join(WD,'meta.json')))
H=np.load(os.path.join(WD,'H.npy')); L,W=LM['length'],LM['width']
P=LM.get('points',[]); Ls=LM.get('lines',[]); As=LM.get('arcs',[]); FITW=bool(LM.get('fit_width')); W0=W
ARC={'40m':(0,40),'D':(20,13)}   # centre (metres out from goal), radius
for a in As: assert a.get('arc') in ARC,'arc must be "40m" or "D"'
if FITW:
    ys=[p['pitch'][1] for p in P]+[l['y'] for l in Ls if 'y' in l]
    assert As and any(y in (0,W0) for y in ys),'fit_width needs an arc and a sideline landmark (y 0 or y = width)'
def newy(y,w): return 0 if y==0 else w if y==W0 else y-W0/2+w/2
def arcpts(name,w,n=241):
    c,r=ARC[name]; t=np.linspace(-np.pi/2,np.pi/2,n); q=np.c_[c+r*np.cos(t),w/2+r*np.sin(t)]
    return q[(q[:,1]>=0)&(q[:,1]<=w)]
assert len(P)>=4,'need at least 4 ground points'
def toref(i,px): return cv2.perspectiveTransform(np.float32(px).reshape(-1,1,2),H[i]).reshape(-1,2)
src=np.float32([p['pitch'] for p in P]); dst=np.vstack([toref(p['frame'],[p['px']]) for p in P]).astype(np.float32)
G0,_=cv2.findHomography(src,dst,0); G0/=G0[2,2]
def Gm(q): return np.append(q,1).reshape(3,3)
def proj(G,i,X):
    M=np.linalg.inv(H[i])@G; x=(M@np.c_[np.asarray(X,float),np.ones(len(X))].T).T; return x[:,:2]/x[:,2:]
def arcdist(G,i,name,w,px):   # pixel distance from each point to the projected arc
    M=np.linalg.inv(H[i])@G; q=arcpts(name,w); v=(M@np.c_[q,np.ones(len(q))].T).T
    ok=v[:,2]*np.sign(M[2]@[20,w/2,1])>1e-9; q=v[:,:2]/np.where(ok,v[:,2],1)[:,None]
    a,b=q[:-1],q[1:]; k=ok[:-1]&ok[1:]; a,b=a[k],b[k]
    if not len(a): return np.full(len(px),1e3)
    px=np.asarray(px,float); d=b-a; s=np.clip(((px[:,None]-a)*d).sum(2)/((d**2).sum(1)+1e-9),0,1)
    return np.sqrt(((a+s[...,None]*d-px[:,None])**2).sum(2).min(1)+1e-9)
def resid(q):
    w=q[8]*W0 if FITW else W0; q=q[:8]
    G=Gm(q); r=[]
    for p in P: r+=list((proj(G,p['frame'],[[p['pitch'][0],newy(p['pitch'][1],w)]])[0]-p['px']))
    for l in Ls:
        A=[[l['x'],0],[l['x'],w]] if 'x' in l else [[0,newy(l['y'],w)],[L,newy(l['y'],w)]]
        a,b=proj(G,l['frame'],A); d=b-a; n=np.array([-d[1],d[0]])/np.linalg.norm(d)
        r+=[float((np.array(q2)-a)@n) for q2 in l['px']]
    for a in As: r+=list(arcdist(G,a['frame'],a['arc'],w,a['px']))
    return np.array(r)
s=least_squares(resid,np.r_[G0.ravel()[:8],1.0] if FITW else G0.ravel()[:8],loss='soft_l1',f_scale=3,x_scale='jac',max_nfev=5000); G=Gm(s.x[:8]); r=resid(s.x); k=0
if FITW:   # keep the file, G.npy and the later scripts on the solved width
    W1=s.x[8]*W0; W=round(float(W1),1); G=G@np.array([[1,0,0],[0,1,(W1-W)/2],[0,0,1.]]); G/=G[2,2]
    for p in P: p['pitch'][1]=round(float(newy(p['pitch'][1],W)),2)
    for l in Ls:
        if 'y' in l: l['y']=round(float(newy(l['y'],W)),2)
    LM['width']=W; json.dump(LM,open(sys.argv[2],'w'),indent=1)
    print('solved pitch width: %.1f m (started from %g; normal is 80-90). Saved to %s'%(W,W0,sys.argv[2]))
np.save(os.path.join(WD,'G.npy'),G)
print('landmark errors in pixels (over ~8 px means a misread landmark or a wrong line identity):')
for p in P: print('  %-28s %5.1f'%(p.get('what','point'),np.hypot(*r[k:k+2]))); k+=2
for l in Ls: n=len(l['px']); print('  %-28s %5.1f (rms)'%(l.get('what','line'),np.sqrt(np.mean(r[k:k+n]**2)))); k+=n
for a in As: n=len(a['px']); print('  %-28s %5.1f (rms)'%(a.get('what',a['arc']),np.sqrt(np.mean(r[k:k+n]**2)))); k+=n
print('overall rms %.1f px'%np.sqrt(np.mean(r**2)))
def draw(i,f):
    segs=[]
    for x in (0,13,20,45,65,L/2,L-65,L-45,L-20,L-13,L): segs.append([[x,0],[x,W]])
    segs+= [[[0,0],[L,0]],[[0,W],[L,W]]]
    for e in (0,L):
        sg=1 if e==0 else -1
        for dep,hw in ((4.5,7),(13,9.5)):
            segs+=[[[e,W/2-hw],[e+sg*dep,W/2-hw]],[[e+sg*dep,W/2-hw],[e+sg*dep,W/2+hw]],[[e+sg*dep,W/2+hw],[e,W/2+hw]]]
        arc=[[e+sg*(20+13*np.sin(a)),W/2+13*np.cos(a)] for a in np.linspace(0,np.pi,25)]
        segs+=[[arc[j],arc[j+1]] for j in range(24)]
    if any(a['arc']=='40m' for a in As): q=arcpts('40m',W,41); segs+=[[q[j],q[j+1]] for j in range(len(q)-1)]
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

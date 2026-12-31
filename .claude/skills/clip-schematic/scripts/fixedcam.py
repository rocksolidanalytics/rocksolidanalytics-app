"""Calibrate a fixed camera (TV gantry, tripod) that pans and zooms, across cuts, with no drift.
usage: python3 fixedcam.py WORKDIR LANDMARKS.json      (run shots.py first and set "use" in shots.json)
Every shot in use needs landmarks from at least one of its frames; give the most to the clearest frame.
LANDMARKS.json is the calib.py format (frame numbers of the clip), plus:
  "goal_side": "left" | "right"     the side of the picture the goal is on (required)
  "x": "half" | "far65" | "far45"   for halfway and the other end's lines, in points and lines
  "fit_width", "fit_length": true   solve the size; length needs a line from the other end
  "strict_shots": [2]               shots where the fit snaps to an ad-board edge: need grass both sides of the paint
Solves the camera's position once, from several starting points, then pan, tilt and zoom in every frame by
snapping to the paint. Writes cam.npz, camcheck_shot<n>.jpg (look at every one) and prints how well it sits."""
import sys,time,multiprocessing as mp
from cam import *
from scipy.optimize import least_squares
WD=sys.argv[1]; LM=json.load(open(sys.argv[2])); S=json.load(open(os.path.join(WD,'shots.json'))); USE=[s for s in S['shots'] if s.get('use',True)]
cam=Cam(S['w'],S['h'],LM['goal_side']); K=cam.k; W0,L0=float(LM.get('width',88)),float(LM.get('length',145)); FW,FL=LM.get('fit_width'),LM.get('fit_length')
Ps,Ls,As=LM.get('points',[]),LM.get('lines',[]),LM.get('arcs',[]); ARC={'40m':(0,40),'D':(20,13)}; A40=any(a['arc']=='40m' for a in As) or LM.get('arc40',False)
FR=sorted({o['frame'] for o in Ps+Ls+As}); shot=lambda f:next((s['n'] for s in USE if s['a']<=f<=s['b']),None)
def X(x,L): return L/2 if x=='half' else L-float(x[3:]) if isinstance(x,str) else float(x)
def Y(y,W): return 0. if y==0 else W if y==W0 else y-W0/2+W/2
def ld(P,a,b): d=b-a; return (P-a)@A([-d[1],d[0]])/np.hypot(*d)
def resid(f,q,C,W,L,full=False):
    G=cam.G(q,C); o=[]
    ctr=pj(np.linalg.inv(G),[[cam.w/2,cam.h*.7]])[0]
    for p in Ps:
        if p['frame']==f: o.append((p.get('what','point'),(pj(G,[[X(p['pitch'][0],L),Y(p['pitch'][1],W)]])[0]-p['px'])))
    for l in Ls:
        if l['frame']!=f: continue
        if 'x' in l: x=X(l['x'],L); e=[[x,W*.5],[x,W]]
        else: y=Y(l['y'],W); c=float(np.clip(ctr[0],20,L-20)); e=[[c-15,y],[c+15,y]]
        o.append((l.get('what','line'),ld(A(l['px']),*pj(G,e))))
    for a in As:
        if a['frame']==f: Z=pj(G,arc(*ARC[a['arc']],W,700)); o.append((a.get('what',a['arc']),A([np.hypot(*(Z-p).T).min() for p in A(a['px'])])))
    return o if full else np.concatenate([v for _,v in o]).clip(-1e4,1e4)
def aim(f,C):   # first guess: point the camera at the middle of what that frame shows
    M=[[X(p['pitch'][0],L0),p['pitch'][1]] for p in Ps if p['frame']==f]+[[X(l['x'],L0),W0/2] for l in Ls if l['frame']==f and 'x' in l]
    m=np.mean(M,0) if M else [45,W0/2]; d=A([cam.sg*m[0],m[1],0])-C; best=None
    for fl in (.9,1.6,2.8):
        q0=A([np.arctan2(d[0],d[1]),np.arctan2(-d[2],np.hypot(d[0],d[1])),0,fl*K])
        s=least_squares(lambda q:np.r_[resid(f,q,C,W0,L0),q[2]*200],q0,loss='soft_l1',f_scale=5*K,x_scale=[.01,.01,.01,.02],max_nfev=80)
        if .3*K<s.x[3]<12*K and (best is None or s.cost<best.cost): best=s
    return best.x if best else q0
def solve(c0):
    C0=A([cam.sg*c0[0],c0[1],c0[2]]); q0=np.r_[C0/[100,100,50],1,1,np.concatenate([aim(f,C0) for f in FR])]
    def r(v):
        C=v[:3]*[100,100,50]; W=v[3]*W0 if FW else W0; L=v[4]*L0 if FL else L0
        return np.r_[np.concatenate([resid(f,v[5+4*i:9+4*i],C,W,L) for i,f in enumerate(FR)])/K,(v[3]-1)*W0/1.5,(v[4]-1)*L0/3,v[7+4*np.arange(len(FR))]*60]
    s=least_squares(r,q0,loss='soft_l1',f_scale=2,x_scale='jac',max_nfev=400); return float(s.cost),s.x
def dist(f,strict):   # distance from every pixel to the nearest painted line
    o=lambda n:max(3,int(round(n*K))|1); f=f.astype(np.float32); g=f.mean(2)-.5*np.abs(f[:,:,1]-f[:,:,2]); m=((g-cv2.blur(g,(o(15),o(15))))>9).astype(np.uint8)
    gr=((f[:,:,1]>f[:,:,2]+8)&(f[:,:,1]>f[:,:,0]+20)).astype(np.uint8); gr=cv2.morphologyEx(gr,cv2.MORPH_OPEN,np.ones((o(7),o(7)),np.uint8)); m[cv2.dilate(gr,np.ones((o(9),o(9))))==0]=0
    m[cv2.dilate(((f[:,:,2]-f[:,:,1])>4).astype(np.uint8),np.ones((3,3),np.uint8))>0]=0
    if strict:
        u=[np.zeros_like(gr) for _ in range(4)]
        for k in range(int(3*K),int(9*K)): u[0][k:]|=gr[:-k]; u[1][:-k]|=gr[k:]; u[2][:,k:]|=gr[:,:-k]; u[3][:,:-k]|=gr[:,k:]
        m[((u[0]&u[1])|(u[2]&u[3]))==0]=0; m[u[0]==0]=0
    for x0,y0,x1,y1 in S.get('masks',[]): m[y0:y1,x0:x1]=0
    return cv2.distanceTransform(1-m,cv2.DIST_L2,3)
def one(job):
    s,C,W,L,refs=job; cv2.setNumThreads(1); t0=time.time(); a,b=s['a'],s['b']; cap=cv2.VideoCapture(S['video']); cap.set(cv2.CAP_PROP_POS_FRAMES,a); fr=[]
    for _ in range(b-a+1):
        ok,f=cap.read()
        if not ok: break
        fr.append(f)
    b=a+len(fr)-1; strict=s['n'] in LM.get('strict_shots',[]); P=np.vstack([c[::2] for c in lines(W,L,A40)]); P1=np.c_[P,np.ones(len(P))]; XS=[.01,.01,.01,.02]
    gm=[cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in fr]; mk=np.full(gm[0].shape,255,np.uint8)
    for x0,y0,x1,y1 in S.get('masks',[]): mk[y0:y1,x0:x1]=0
    gx,gy=np.meshgrid(np.linspace(.1,.9,6)*cam.w,np.linspace(.32,.92,4)*cam.h); gp=np.c_[gx.ravel(),gy.ravel()]
    def flow(i,j):
        p=cv2.goodFeaturesToTrack(gm[i],500,.01,7*K,mask=mk)
        if p is None or len(p)<12: return np.eye(3)
        q,st,_=cv2.calcOpticalFlowPyrLK(gm[i],gm[j],p,None,winSize=(21,21),maxLevel=4); k=st.ravel()==1
        H=cv2.findHomography(p[k],q[k],cv2.RANSAC,2.)[0] if k.sum()>=12 else None; return np.eye(3) if H is None else H
    def carry(q,i,j):   # move the camera guess on by the motion of the picture
        t=pj(flow(i,j),gp); Xp=pj(np.linalg.inv(cam.G(q,C)),gp)
        return least_squares(lambda z:(pj(cam.G(z,C),Xp)-t).ravel(),q,loss='soft_l1',f_scale=2*K,x_scale=XS,max_nfev=30).x
    def rs(q,D,q0,tau,full=False):
        v=P1@cam.G(q,C).T; ok=v[:,2]>1; p=v[:,:2]/np.where(ok,v[:,2],1)[:,None]; ok&=(p[:,0]>3)&(p[:,0]<cam.w-4)&(p[:,1]>3)&(p[:,1]<cam.h-4)
        d=np.minimum(cv2.remap(D,p[:,0].clip(-9,9999).astype(np.float32),p[:,1].clip(-9,9999).astype(np.float32),cv2.INTER_LINEAR).ravel()/K,tau)
        if full: return (float(np.median(d[ok])),float((d[ok]<2.5).mean())) if ok.any() else (99.,0.)
        return np.r_[np.where(ok,d,0)/np.sqrt(max(ok.sum(),1)),(q-q0)*[20,20,60,4/K]*.3]
    def fit(q0,i):
        D=dist(fr[i],strict); q=q0
        for t in (14,6): q=least_squares(rs,q,args=(D,q0,t),x_scale=XS,diff_step=1e-5,max_nfev=40).x
        return q,rs(q,D,q0,8,True)
    Q={}; m={}; seeds=sorted((f-a,q) for f,q in refs)
    for i,q in seeds: Q[i],m[i]=fit(q,i)
    for k,(i0,_) in enumerate(seeds):   # each frame is reached from its nearest landmark frame
        lo=0 if k==0 else (seeds[k-1][0]+i0)//2+1; hi=len(fr)-1 if k==len(seeds)-1 else (i0+seeds[k+1][0])//2
        for rng,d in ((range(i0+1,hi+1),-1),(range(i0-1,lo-1,-1),1)):
            for i in rng: Q[i],m[i]=fit(carry(Q[i+d],i+d,i),i)
    q=A([Q[i] for i in range(len(fr))]); mm=A([m[i] for i in range(len(fr))]); ims=[]
    for i in np.linspace(0,len(fr)-1,4).astype(int):
        f=draw(fr[i].copy(),cam.G(Q[i],C),W,L,A40); cv2.putText(f,'f%d'%(a+i),(10,cam.h-18),0,.7*K,(0,255,255),2); ims.append(f)
    cv2.imwrite(os.path.join(WD,'camcheck_shot%d.jpg'%s['n']),np.vstack([np.hstack(ims[:2]),np.hstack(ims[2:])]))
    w=np.argsort(mm[:,1])[:4]; print('shot %d: %d%% of line points within 2.5 px (median frame), worst frames %s, %.0fs'%(s['n'],100*np.median(mm[:,1]),[(int(a+k),round(float(mm[k,1]),2)) for k in w],time.time()-t0),flush=True)
    return a,q,mm
if __name__=='__main__':
    miss=[s['n'] for s in USE if not any(s['a']<=f<=s['b'] for f in FR)]
    if miss: sys.exit('no landmarks in shot(s) %s: add some, or set "use": false in shots.json'%miss)
    bad=[f for f in FR if shot(f) is None]
    if bad: sys.exit('landmark frames %s are not in a shot in use'%bad)
    if any(l['frame']==f and l.get('y') is not None for f in FR for l in Ls)==False and FW: print('note: fit_width without a sideline is weak')
    st=[(x,y,z) for x in (L0/2,L0/4) for y,z in ((-15,10),(-35,20),(-60,35))]; pool=mp.Pool(min(4,mp.cpu_count())); R=sorted(pool.map(solve,st),key=lambda r:r[0])
    v=R[0][1]; C=v[:3]*[100,100,50]; W=float(v[3]*W0) if FW else W0; L=float(v[4]*L0) if FL else L0; q=v[5:].reshape(-1,4)
    print('camera: %.0f m out from the goal line, %.0f m back from the sideline, %.0f m up. pitch %.1f x %.1f'%(cam.sg*C[0],-C[1],C[2],L,W))
    print('starts that agree with the best: %d of %d (one alone means weak landmarks)'%(sum(np.hypot(*(r[1][:2]-v[:2]))*100<3 and r[0]<R[0][0]*1.1+1 for r in R),len(R)))
    print('landmark errors, px rms (over ~8 is a misread or a wrong line):')
    for f,z in zip(FR,q): print('  f%d: '%f+', '.join('%s %.1f'%(n,np.sqrt((e**2).sum() if len(e)==2 and n in [p.get('what','point') for p in Ps] else (e**2).mean())) for n,e in resid(f,z,C,W,L,True)))
    jobs=[(s,C,W,L,[(f,z) for f,z in zip(FR,q) if s['a']<=f<=s['b']]) for s in USE]; Q=np.full((S['frames'],4),np.nan); M=np.full((S['frames'],2),np.nan)
    for a,z,mm in pool.imap_unordered(one,jobs): Q[a:a+len(z)]=z; M[a:a+len(z)]=mm
    np.savez(os.path.join(WD,'cam.npz'),C=C,W=W,L=L,Q=Q,fit=M,goal=LM['goal_side'],arc40=A40); print('wrote cam.npz; now look at every camcheck_shot*.jpg')

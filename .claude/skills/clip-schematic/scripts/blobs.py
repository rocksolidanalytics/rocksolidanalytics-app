"""Find players by kit colour on a calibrated clip: fast, and works on small or blurred players.
usage: python3 blobs.py WORKDIR TEAMS.json      (after fixedcam.py)
TEAMS.json: {"teams": {"Green": "dark", "White": "light", "Ref": "blue"}, "ignore": ["Ref"],
             "paint": [[62, 82, 17, 48]]}
Kit rules, all against the grass: light, dark, blue, red, yellow. One rule per team; two teams with the same rule
cannot be told apart, so use track.py + colours.py there. "paint" lists boxes [x0, x1, y0, y1] in pitch
metres that hold logos or lettering: light shapes that never move in them are dropped.
Writes WORKDIR/people.json: per frame, each person's box, pitch metres, team and track id. It is a draft:
it misses far-off players and merges pairs, so check it with review.py."""
import sys,time,multiprocessing as mp
from cam import *
from scipy.optimize import linear_sum_assignment
WD=sys.argv[1]; T=json.load(open(sys.argv[2])); RULE=T['teams']; IGN=set(T.get('ignore',[])); PAINT=T.get('paint',[]); S,cam,C,W,L,Q,A40=load(WD); K=cam.k
def one(s):
    cv2.setNumThreads(1); t0=time.time(); a,b=s['a'],s['b']; cap=cv2.VideoCapture(S['video']); cap.set(cv2.CAP_PROP_POS_FRAMES,a); w,h=cam.w,cam.h; SG=lines(W,L,A40); tracks=[]; out=[]; nid=0; fps=S['fps']
    for k in range(b-a+1):
        ok,f=cap.read()
        if not ok or np.isnan(Q[a+k,0]): out.append([]); continue
        q=Q[a+k]; G=cam.G(q,C); Gi=np.linalg.inv(G); F=f.astype(np.int16)
        sm=cv2.resize(f,(424,int(424*h/w)),interpolation=cv2.INTER_AREA); bg=cv2.resize(cv2.medianBlur(sm,25),(w,h)).astype(np.int16); d=F-bg
        B,Gc,R=F[:,:,0],F[:,:,1],F[:,:,2]
        MK=dict(light=(d[:,:,0]>38)&(F.min(2)>105),dark=Gc<.80*bg[:,:,1],blue=(B>Gc+15)&(B>90),red=(R>Gc+35)&(R>120),yellow=(R>150)&(Gc>120)&(B<.6*Gc)&(d[:,:,2]>45))
        MK={n:MK[r].astype(np.uint8) for n,r in RULE.items()}; ln=np.zeros((h,w),np.uint8)
        for c in SG:   # rub out the painted lines, or they read as light kit
            v=np.c_[c,np.ones(len(c))]@G.T; o=v[:,2]>1; p=(v[:,:2]/np.where(o,v[:,2],1)[:,None]).clip(-3000,3000).astype(int)
            for u,z,g in zip(p[:-1],p[1:],o[1:]&o[:-1]):
                if g: cv2.line(ln,tuple(map(int,u)),tuple(map(int,z)),1,max(1,int(K*(3+max(0,u[1]/K-150)/55))))
        m=np.zeros((h,w),np.uint8)
        for n,r in RULE.items(): m|=MK[n]&(1-ln) if r=='light' else MK[n]
        for x0,y0,x1,y1 in S.get('masks',[]): m[y0:y1,x0:x1]=0
        o=lambda n:max(1,int(round(n*K)))
        m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((o(7),o(3)),np.uint8)); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((o(2),o(2)),np.uint8))
        n,lab,st,_=cv2.connectedComponentsWithStats(m,connectivity=8); D=[]
        for j in range(1,n):
            x,y,bw,bh,ar=st[j]
            if ar<12*K*K or y+bh>h-2: continue
            v=Gi@[x+bw/2,y+bh-1,1.]; p=v[:2]/v[2]
            if not(-2<p[0]<L+2 and -2<p[1]<W+2): continue
            z=cam.depth(p,q,C)
            if z<5: continue
            H0=q[3]*1000*1.8/z   # how tall a 1.8 m person is at that spot
            if not(.5*H0<bh<1.7*H0 and .12*H0<bw<1.5*H0 and ar>.1*bh*max(bw,.25*bh)): continue
            I=lab[y:y+bh//2+1,x:x+bw]==j; sc={n_:float((M[y:y+bh//2+1,x:x+bw]*I).sum()) for n_,M in MK.items()}
            lt=sum(v_ for n_,v_ in sc.items() if RULE[n_]=='light'); dk=sum(v_ for n_,v_ in sc.items() if RULE[n_]=='dark'); base=lt+dk; t=None
            for n_,r in RULE.items():
                if r in('red','yellow') and sc[n_]>.3*base and sc[n_]>4*K*K: t=n_; break
                if r=='blue' and sc[n_]>.45*base and sc[n_]>4*K*K: t=n_; break
            if t is None:   # white shorts and pale skin mean a dark kit needs only a fair share
                want='dark' if dk>.45*lt else 'light'; t=next((n_ for n_,r in RULE.items() if r==want),max(sc,key=sc.get))
            D.append(dict(b=[int(x),int(y),int(x+bw),int(y+bh)],p=[round(float(p[0]),2),round(float(p[1]),2)],t=t))
        act=[t for t in tracks if k-t['k']<=.67*fps]
        if act and D:
            M=A([[np.hypot(t['p'][0]+t['v'][0]*(k-t['k'])-e['p'][0],(t['p'][1]+t['v'][1]*(k-t['k'])-e['p'][1])*.8)+(0 if max(t['c'],key=t['c'].get)==e['t'] else 1.6) for e in D] for t in act]); r,c=linear_sum_assignment(np.minimum(M,50))
            for i,j in zip(r,c):
                t=act[i]; g=k-t['k']; e=D[j]
                if M[i,j]<2.6+3.6*g/fps:
                    v=(A(e['p'])-t['p'])/g; t['v']=(.93*A(t['v'])+.07*v).clip(-9.5/fps,9.5/fps); t['p']=.5*(A(t['p'])+t['v']*g)+.5*A(e['p']); t['k']=k; t['n']+=1; t['c'][e['t']]=t['c'].get(e['t'],0)+1; t['h'].append(e['p']); e['id']=t['id']
        for e in D:
            if 'id' not in e: nid+=1; e['id']=nid; tracks.append(dict(id=nid,p=A(e['p']),v=np.zeros(2),k=k,n=1,c={e['t']:1},h=[e['p']]))
        out.append(D)
    team={}
    for t in tracks:
        n_=max(t['c'],key=t['c'].get); P=A(t['h']); m_=np.median(P,0); still=np.hypot(*(np.percentile(P,85,0)-np.percentile(P,15,0)))<.55
        if t['n']>=.27*fps and not(RULE[n_]=='light' and still and any(x0<m_[0]<x1 and y0<m_[1]<y1 for x0,x1,y0,y1 in PAINT)): team[t['id']]=n_
    out=[[dict(b=e['b'],p=e['p'],id=e['id'],team=team[e['id']]) for e in D if e['id'] in team and team[e['id']] not in IGN] for D in out]
    print('shot %d: %d frames, %.1f people seen on average, %.0fs'%(s['n'],len(out),np.mean([len(D) for D in out]),time.time()-t0),flush=True); return a,out
if __name__=='__main__':
    O=[[] for _ in range(S['frames'])]
    with mp.Pool(min(4,mp.cpu_count())) as pool:
        for a,o in pool.imap_unordered(one,[s for s in S['shots'] if s.get('use',True)]): O[a:a+len(o)]=o
    json.dump(O,open(os.path.join(WD,'people.json'),'w')); print('wrote people.json')

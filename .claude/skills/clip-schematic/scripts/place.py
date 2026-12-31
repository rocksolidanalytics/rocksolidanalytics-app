"""Turn feet read off review.py sheets into pitch positions and spec players.
usage: python3 place.py WORKDIR PLACES.txt [OUT.json]
PLACES.txt, one line per key moment: the time, then Team:id x,y for each player (clip pixels, at the feet).
  0.1  Green:7 129,172  White:a 48,184
  2.0  Green:7 326,202  White:a 258,207
  2.4  Green:7 -        ("-" for a time inside a cutaway: positions are filled in from either side)
Keep the same id for the same player at every time. Prints each path in metres and flags anyone faster than 8.5 m/s,
which nearly always means two players swapped. Writes {"times", "players"} for spec.json: small wobbles
are held still, and a gap of up to two key moments is filled in."""
import sys
from cam import *
WD,F=sys.argv[1:3]; OUT=sys.argv[3] if len(sys.argv)>3 else os.path.join(WD,'places.json'); S,cam,C,W,L,Q,A40=load(WD); P={}; T=[]
for l in open(F):
    a=l.split('#')[0].split()
    if not a: continue
    t=float(a[0]); T.append(t); i=min(round(t*S['fps']),S['frames']-1)
    for n,q in zip(a[1::2],a[2::2]):
        P.setdefault(n,{})
        if q=='-': continue
        if np.isnan(Q[i,0]): sys.exit('%.2fs is not in a measured shot: use "-" there'%t)
        P[n][t]=pj(np.linalg.inv(cam.G(Q[i],C)),[A(q.split(','))])[0]
T=sorted(set(T)); out=[]
for n,d in P.items():
    k=sorted(d); fast=['%g-%gs %.1f m/s'%(a,b,np.hypot(*(d[b]-d[a]))/(b-a)) for a,b in zip(k,k[1:]) if np.hypot(*(d[b]-d[a]))/(b-a)>8.5]
    print(n,' '.join('%g:%.0f,%.0f'%(t,*d[t]) for t in k),'  TOO FAST '+'; '.join(fast) if fast else '')
    off=[t for t in k if not(-2<d[t][0]<L+2 and -2<d[t][1]<W+2)]
    if off: print('   off the pitch at',off)
    o=[]
    for t in T:
        a=[q for q in k if q<t]; b=[q for q in k if q>t]
        if t in d: o.append(d[t])
        elif a and b and T.index(b[0])-T.index(a[-1])<=3: u=(t-a[-1])/(b[0]-a[-1]); o.append(d[a[-1]]*(1-u)+d[b[0]]*u)
        else: o.append(None)
    last=None
    for i,q in enumerate(o):
        if q is not None and last is not None and np.hypot(*(q-last))<1.3: o[i]=last
        else: last=q
    out.append(dict(id=n,team=n.split(':')[0],path=[None if q is None else [round(float(np.clip(q[0],0,L)),1),round(float(np.clip(q[1],.5,W-.5)),1)] for q in o]))
json.dump(dict(times=T,players=out),open(OUT,'w'),indent=1); print('wrote',OUT,'- pitch %.1f x %.1f'%(L,W))

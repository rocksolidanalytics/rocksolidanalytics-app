"""Turn tracks into pitch positions and draft a keyframe spec for render.py.
usage: python3 positions.py WORKDIR TEAMS.json T1 T2 T3 ...   (key moments in seconds)
TEAMS.json (rgb from colours.py; a team can list several shades, e.g. sun and shade):
            { "teams": { "Blue":  {"rgb": [[81,86,132],[93,91,102]], "draw": "#3b82f6"},
                         "White": {"rgb": [235,235,235], "draw": "#f6f7f5"},
                         "White GK": {"rgb": [240,170,40], "draw": "#f5a532", "keeper": true} },
              "ignore": { "Ref": {"rgb": [220,40,40]}, "Steward": {"rgb": [255,140,0]} },
              "max_colour_distance": 30 }
Writes WORKDIR/draft_spec.json and WORKDIR/review_<t>.jpg (each person boxed with id, team and
pitch metres). Read the review images, then edit the draft: fix teams, merge ids that are one
player, delete people who are not players, add anyone the camera missed, add the ball."""
import sys,json,os,collections,cv2,numpy as np
WD=sys.argv[1]; TM=json.load(open(sys.argv[2])); KT=[float(t) for t in sys.argv[3:]]
meta=json.load(open(os.path.join(WD,'meta.json'))); FPS=meta['fps']
H=np.load(os.path.join(WD,'H.npy')); G=np.load(os.path.join(WD,'G.npy')); T=json.load(open(os.path.join(WD,'tracks.json')))
LMj=json.load(open(os.path.join(WD,'landmarks.json'))) if os.path.exists(os.path.join(WD,'landmarks.json')) else {}
L=LMj.get('length',145); W=LMj.get('width',88)
def rgb2lab(c): return cv2.cvtColor(np.uint8([[c[::-1]]]),cv2.COLOR_BGR2LAB)[0,0].astype(float)
def shades(v): return v['rgb'] if isinstance(v['rgb'][0],list) else [v['rgb']]   # one colour or a list of shades
ref=[(k,rgb2lab(c)) for grp in (TM['teams'],TM.get('ignore',{})) for k,v in grp.items() for c in shades(v)]
MAXD=TM.get('max_colour_distance',30)
def label(lab):
    d,best=min((np.linalg.norm(np.array(lab)-c),k) for k,c in ref)
    return best if d<MAXD else None
GSP=os.path.join(WD,'Gs.npy'); Gs=np.load(GSP) if os.path.exists(GSP) else None
def P2I(i): return Gs[i] if Gs is not None else np.linalg.inv(H[i])@G   # pitch -> image of frame i
def topitch(i,x,y):
    v=np.linalg.inv(P2I(i))@[x,y,1]; return v[:2]/v[2]
tr=collections.defaultdict(list)
for i,ds in enumerate(T):
    for d in ds:
        if d['c']!=0 or d['id']<0: continue
        x1,y1,x2,y2=d['b']; p=topitch(i,(x1+x2)/2,y2)
        if -2<p[0]<L+2 and -2<p[1]<W+2: tr[d['id']].append((i,p,label(d['lab'])))
team={}
for k,v in tr.items():
    c=collections.Counter(l for _,_,l in v if l)
    if c and c.most_common(1)[0][1]>=max(3,0.4*len(v)): team[k]=c.most_common(1)[0][0]
raw={k:{i:p for i,p,_ in v} for k,v in tr.items() if k in team and team[k] in TM['teams'] and len(v)>=8}
# link broken tracks: same team, starts soon after the other ends, close by
merged={}; alias={}
for k in sorted(raw,key=lambda k:min(raw[k])):
    s=min(raw[k]); best=None
    for m,d in merged.items():
        if team[m]!=team[k]: continue
        e=max(d)
        if 0<s-e<=60:
            dist=np.hypot(*(d[e]-raw[k][s]))
            if dist<4+0.08*(s-e) and (best is None or dist<best[0]): best=(dist,m)
    if best: merged[best[1]].update(raw[k]); alias[k]=best[1]
    else: merged[k]=dict(raw[k]); alias[k]=k
players=[]; edge_people=[]
for m,d in merged.items():
    path=[]
    for t in KT:
        c=int(t*FPS); near=[d[i] for i in range(c-int(FPS/2),c+int(FPS/2)+1) if i in d]
        path.append(np.median(near,0).round(1).tolist() if near else None)
    if not any(path): continue
    ys=np.array([q[1] for q in path if q]); xs=np.array([q[0] for q in path if q])
    edge=np.median(ys)>W-3 or np.median(ys)<1.5 or np.median(xs)<1.0   # subs/crowd on a sideline, umpires on the end line
    (edge_people if edge else players).append(dict(id='t%d'%m,team=team[m],path=path))
# join fragments across key moments: same team, no overlap, close where one ends and the next starts
def span(p): idx=[j for j,q in enumerate(p['path']) if q]; return idx[0],idx[-1]
changed=True
while changed:
    changed=False; best=None
    for a in players:
        for b in players:
            if a is b or a['team']!=b['team']: continue
            a0,a1=span(a); b0,b1=span(b)
            if b0<=a1: continue
            gap=KT[b0]-KT[a1]; dist=np.hypot(*(np.array(b['path'][b0])-a['path'][a1]))
            if dist<5+3*gap and (best is None or dist<best[0]): best=(dist,a,b)
    if best:
        _,a,b=best; a['path']=[q if q else r for q,r in zip(a['path'],b['path'])]; a['id']+='+'+b['id']; players.remove(b); changed=True
spec=dict(video=meta['video'],title='TITLE',subtitle='schematic \u00b7 positions approximate',
          pitch=dict(length=L,width=W,goal_side='left',xmax=min(74,L/2+1)),
          teams={k:dict(draw=v['draw'],keeper=v.get('keeper',False)) for k,v in TM['teams'].items()},
          times=KT,players=players,set_aside_edge_people=edge_people,ball=None,phases=[[0,'PHASE','#6ebef0']],stills=KT)
json.dump(spec,open(os.path.join(WD,'draft_spec.json'),'w'),indent=1)
cap=cv2.VideoCapture(meta['video'])
for t in KT:
    i=int(t*FPS); cap.set(cv2.CAP_PROP_POS_FRAMES,i); ok,f=cap.read()
    if not ok: continue
    for x in (0,13,20,45,65,L/2):
        a=P2I(i)@[x,0,1]; b=P2I(i)@[x,W,1]
        if a[2]>0 and b[2]>0: cv2.line(f,tuple((a[:2]/a[2]).astype(int)),tuple((b[:2]/b[2]).astype(int)),(255,0,255),1)
    for d in T[i] if i<len(T) else []:
        if d['c']!=0: continue
        x1,y1,x2,y2=map(int,d['b']); p=topitch(i,(x1+x2)/2,y2); k=alias.get(d['id'])
        tag=('t%d %s'%(k,team[k])) if k is not None else ('(%s)'%(label(d['lab']) or '?'))
        col=(0,255,255) if k is not None else (128,128,128)
        cv2.rectangle(f,(x1,y1),(x2,y2),col,1)
        cv2.putText(f,tag,(x1-4,y1-4),0,0.35,col,1,cv2.LINE_AA); cv2.putText(f,'%.0f,%.0f'%tuple(p),(x1-4,y2+11),0,0.35,col,1,cv2.LINE_AA)
    cv2.imwrite(os.path.join(WD,'review_%.1f.jpg'%t),f)
print('players in draft:',collections.Counter(p['team'] for p in players),' set aside on sidelines/end line:',len(edge_people)); print('wrote',os.path.join(WD,'draft_spec.json'))

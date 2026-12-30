"""Find the kit colours in a clip: clusters shirt colours from tracks.json and shows sample crops.
usage: python3 colours.py WORKDIR [K=6]
Prints each cluster's RGB and size and writes WORKDIR/colours.jpg (a row of player crops per
cluster). Name the clusters (team, keeper, referee, steward) and copy the RGB into TEAMS.json."""
import sys,os,json,cv2,numpy as np
WD=sys.argv[1]; K=int(sys.argv[2]) if len(sys.argv)>2 else 6
meta=json.load(open(os.path.join(WD,'meta.json'))); T=json.load(open(os.path.join(WD,'tracks.json')))
D=[(i,d) for i,ds in enumerate(T) for d in ds if d['c']==0 and (d['b'][3]-d['b'][1])>18]
# keep only people standing on the pitch (needs calib.py first; otherwise the crowd swamps the clusters)
if os.path.exists(os.path.join(WD,'G.npy')):
    H=np.load(os.path.join(WD,'H.npy')); G=np.load(os.path.join(WD,'G.npy')); LM=json.load(open(os.path.join(WD,'landmarks.json')))
    Gs=np.load(os.path.join(WD,'Gs.npy')) if os.path.exists(os.path.join(WD,'Gs.npy')) else None
    def onpitch(i,d):
        M=np.linalg.inv(Gs[i]) if Gs is not None else np.linalg.inv(G)@H[i]
        v=M@[(d['b'][0]+d['b'][2])/2,d['b'][3],1]; x,y=v[:2]/v[2]
        return -1<x<LM['length']+1 and -1<y<LM['width']+1
    D=[(i,d) for i,d in D if onpitch(i,d)]
else: print('no G.npy yet: run calib.py first or the crowd will swamp the clusters')
X=np.float32([d['lab'] for _,d in D]); X[:,0]*=0.5   # lighting matters less than hue
_,lab,cent=cv2.kmeans(X,K,None,(cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_MAX_ITER,50,0.5),5,cv2.KMEANS_PP_CENTERS)
cap=cv2.VideoCapture(meta['video']); rows=[]; rng=np.random.default_rng(0)
for k in np.argsort(-np.bincount(lab.ravel(),minlength=K)):
    idx=np.where(lab.ravel()==k)[0]; c=cent[k].copy(); c[0]*=2
    rgb=cv2.cvtColor(np.uint8([[c]]),cv2.COLOR_LAB2BGR)[0,0][::-1].tolist()
    print('cluster %d: rgb %s  detections %d'%(k,rgb,len(idx)))
    crops=[]
    for j in rng.choice(idx,min(10,len(idx)),replace=False):
        i,d=D[j]; cap.set(cv2.CAP_PROP_POS_FRAMES,i); ok,f=cap.read()
        x1,y1,x2,y2=map(int,d['b']); cr=f[max(y1,0):y2,max(x1,0):x2]
        if cr.size: crops.append(cv2.resize(cr,(40,80)))
    row=np.hstack(crops+[np.zeros((80,40*(10-len(crops)),3),np.uint8)] if len(crops)<10 else crops)
    sw=np.full((80,120,3),rgb[::-1],np.uint8); cv2.putText(sw,'%d'%k,(5,30),0,0.9,(0,0,0),3); cv2.putText(sw,'%d'%k,(5,30),0,0.9,(255,255,255),1)
    rows.append(np.hstack([sw,row]))
cv2.imwrite(os.path.join(WD,'colours.jpg'),np.vstack(rows)); print('wrote',os.path.join(WD,'colours.jpg'))

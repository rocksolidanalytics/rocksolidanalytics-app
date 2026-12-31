"""Shared helpers for the fixed-camera method (fixedcam.py, blobs.py, review.py, place.py). Not run directly.
The camera stays at one spot C and only pans, tilts, rolls and zooms, so each frame needs four numbers
q = (pan, tilt, roll, focal length / 1000), and every shot from that camera shares C and the pitch size."""
import json,os,cv2,numpy as np
A=lambda l:np.array(l,float)
def Rm(p,t,r):
    f=A([np.sin(p)*np.cos(t),np.cos(p)*np.cos(t),-np.sin(t)]); rt=A([np.cos(p),-np.sin(p),0]); dn=np.cross(f,rt); c,s=np.cos(r),np.sin(r)
    return np.array([c*rt+s*dn,-s*rt+c*dn,f])
class Cam:
    """goal 'right' or 'left': the side of the picture the goal is on. C = (across the picture, back, up) in metres."""
    def __init__(s,w,h,goal): s.w,s.h,s.sg,s.k=w,h,(-1 if goal=='right' else 1),w/848
    def G(s,q,C):   # pitch (x out from goal, y from camera side) -> image
        K=A([[q[3]*1000,0,s.w/2],[0,q[3]*1000,s.h/2],[0,0,1]]); return K@Rm(*q[:3])@np.c_[[s.sg,0,0],[0,1,0],-A(C)]
    def depth(s,p,q,C): return float((A([s.sg*p[0],p[1],0])-C)@Rm(*q[:3])[2])
def pj(G,X): v=np.c_[A(X),np.ones(len(X))]@G.T; return v[:,:2]/v[:,2:]
def arc(c,r,W,n=200): t=np.linspace(-np.pi/2,np.pi/2,n); P=np.c_[c+r*np.cos(t),W/2+r*np.sin(t)]; return P[(P[:,1]>=0)&(P[:,1]<=W)]
def lines(W,L,arc40=True):   # every painted line as a list of point runs
    o=[np.c_[np.full(300,x),np.linspace(0,W,300)] for x in (0,13,20,45,65,L/2,L-65,L-45,L-20,L-13,L)]
    o+=[np.c_[np.linspace(0,L,500),np.full(500,y)] for y in (0,W)]+[arc(20,13,W,120)]
    e=arc(20,13,W,120); o.append(np.c_[L-e[:,0],e[:,1]])
    if arc40: a=arc(0,40,W,300); o+=[a,np.c_[L-a[:,0],a[:,1]]]
    return o
def load(WD):   # what fixedcam.py solved
    S=json.load(open(os.path.join(WD,'shots.json'))); Z=np.load(os.path.join(WD,'cam.npz')); cam=Cam(S['w'],S['h'],str(Z['goal']))
    return S,cam,Z['C'],float(Z['W']),float(Z['L']),Z['Q'],bool(Z['arc40'])
def draw(f,G,W,L,arc40=True,col=(255,0,255)):
    for c in lines(W,L,arc40):
        v=np.c_[c,np.ones(len(c))]@G.T; ok=v[:,2]>1; p=(v[:,:2]/np.where(ok,v[:,2],1)[:,None]).clip(-5000,5000).astype(int)
        for a,b,o in zip(p[:-1],p[1:],ok[1:]&ok[:-1]):
            if o: cv2.line(f,tuple(map(int,a)),tuple(map(int,b)),col,1,cv2.LINE_AA)
    return f

"""Detect and track people (and the ball) with YOLOv8 + ByteTrack, and record shirt colour.
usage: python3 track.py VIDEO WORKDIR      writes WORKDIR/tracks.json (one list of detections per frame)
First run downloads yolov8s.pt (about 22 MB) into the current directory."""
import sys,json,os,cv2,numpy as np
from ultralytics import YOLO
V,WD=sys.argv[1],sys.argv[2]; m=YOLO('yolov8s.pt'); out=[]
for r in m.track(V,imgsz=1280,conf=0.15,classes=[0,32],tracker='bytetrack.yaml',stream=True,verbose=False,persist=True):
    f=r.orig_img; lab=cv2.cvtColor(f,cv2.COLOR_BGR2LAB); dets=[]
    for b in r.boxes:
        x1,y1,x2,y2=map(float,b.xyxy[0]); c=int(b.cls[0]); tid=int(b.id[0]) if b.id is not None else -1
        ya,yb=int(y1+0.2*(y2-y1)),int(y1+0.5*(y2-y1)); xa,xb=int(x1+0.25*(x2-x1)),int(x2-0.25*(x2-x1))
        p=lab[max(ya,0):max(yb,ya+1),max(xa,0):max(xb,xa+1)].reshape(-1,3)
        if len(p)==0: continue
        dets.append(dict(id=tid,c=c,b=[round(x1,1),round(y1,1),round(x2,1),round(y2,1)],conf=round(float(b.conf[0]),3),lab=np.median(p,0).round(1).tolist()))
    out.append(dets)
json.dump(out,open(os.path.join(WD,'tracks.json'),'w')); print('frames',len(out))

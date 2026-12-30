"""Enlarged crop of one frame with pixel rulers, for reading landmark coordinates.
usage: python3 zoom.py VIDEO OUT.jpg FRAME x0 y0 x1 y1 [SCALE=3]
Ticks every 10 px, labels every 50 px, in original-frame pixels: read a point straight off it."""
import sys,cv2
V,O,i,x0,y0,x1,y1=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:8]); s=int(sys.argv[8]) if len(sys.argv)>8 else 3
cap=cv2.VideoCapture(V); cap.set(cv2.CAP_PROP_POS_FRAMES,i); ok,f=cap.read(); assert ok,'no frame %d'%i
c=cv2.resize(f[y0:y1,x0:x1],None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC)
for x in range((x0//10+1)*10,x1,10):
    X=(x-x0)*s; cv2.line(c,(X,0),(X,6 if x%50 else 16),(0,255,255),1)
    if x%50==0: cv2.putText(c,str(x),(X+2,28),0,0.5,(0,255,255),1)
for y in range((y0//10+1)*10,y1,10):
    Y=(y-y0)*s; cv2.line(c,(0,Y),(6 if y%50 else 16,Y),(0,255,255),1)
    if y%50==0: cv2.putText(c,str(y),(18,Y+5),0,0.5,(0,255,255),1)
cv2.putText(c,'f%d'%i,(c.shape[1]-70,c.shape[0]-8),0,0.6,(0,0,255),2); cv2.imwrite(O,c); print(O)

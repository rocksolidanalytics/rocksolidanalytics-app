"""Contact sheet of a clip with a timestamp on every tile.
usage: python3 sheet.py VIDEO OUT.jpg START DUR FPS COLS [crop=w:h:x:y] [scale=WIDTH]
e.g.   python3 sheet.py clip.mp4 over.jpg 0 25 0.67 4 scale=480   (overview)
       python3 sheet.py clip.mp4 kick.jpg 8.5 2 5 2 crop=848:200:0:150   (close look)"""
import sys,subprocess
v,out,st,du,fps,cols=sys.argv[1:7]; crop=sc=None
for a in sys.argv[7:]:
    k,val=a.split('=',1)
    if k=='crop': crop=val
    if k=='scale': sc=val
vf=['fps='+fps]
if crop: vf.append('crop='+crop)
if sc: vf.append('scale=%s:-1'%sc)
vf.append("drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf:text='%%{eif\\:t+%s\\:d}.%%{eif\\:mod((t+%s)*10\\,10)\\:d}s':x=w-tw-6:y=h-th-6:fontcolor=yellow:fontsize=18:box=1:boxcolor=black@0.5"%(st,st))
n=max(1,int(round(float(du)*float(fps)))); rows=-(-n//int(cols)); vf.append('tile=%sx%d'%(cols,rows))
subprocess.run(['ffmpeg','-v','error','-y','-ss',st,'-t',du,'-i',v,'-vf',','.join(vf),'-frames:v','1',out],check=True)
print(out)

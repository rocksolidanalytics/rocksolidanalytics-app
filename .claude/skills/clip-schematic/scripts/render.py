"""Render the clip beside an animated schematic pitch map, from a keyframe spec.
usage: python3 render.py SPEC.json OUT.mp4
SPEC fields (see SKILL.md for the full format):
  video, title, subtitle, pitch{length,width,goal_side:'left'|'right',xmax}, teams{name:{draw,keeper}},
  times[...] (keyframe seconds), players[{id,team,label?,path:[[x,y]|null per time]}],
  ball[[x,y] per time] or null, phases[[start_s,NAME,'#hex','one-line read'?]], events[{t,dur,from,to,label,keep?}] (keep: seconds the line stays after landing), stills[s],
  zones[{t0,t1,team,x0,x1,y0?,y1?,label}] (shaded band a team covers), outcome{t,t1?,text,result:'won'|'lost'|'contested'} (t1: when the tag goes)
Pitch metres: x out from the goal line of the end shown, y from the camera-side sideline.
Dots ease between keyframes (smoothstep), so a player who holds a position stays still. The ball moves at a steady pace. Next to a
null a player is shown for "hold" seconds (default 0.8) either side of the keyframe where he is known."""
import sys,os,subprocess,cv2,numpy as np,json
from PIL import Image,ImageDraw,ImageFont
S_=json.load(open(sys.argv[1])); OUT=sys.argv[2]
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import check_rules
_e,_n=check_rules.check(json.loads(json.dumps(S_)))
for n in _n: print('note:',n)
for e in _e: print('ERROR:',e)
if _e and '--force' not in sys.argv: sys.exit('rules check failed: fix the spec (python3 check_rules.py SPEC --fix helps) or pass --force')
cap=cv2.VideoCapture(S_['video']); FPS=cap.get(cv2.CAP_PROP_FPS); N=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
P=S_['pitch']; W=float(P['width']); GY=W/2; XMAX=float(P.get('xmax',74)); RIGHT=P.get('goal_side','left')=='right'
TK=[float(t) for t in S_['times']]
def hexc(h): h=h.lstrip('#'); return tuple(int(h[j:j+2],16) for j in (0,2,4))
FB='/usr/share/fonts/opentype/inter/Inter-Bold.otf'; FMd='/usr/share/fonts/opentype/inter/Inter-Medium.otf'
if not os.path.exists(FB): FB=FMd='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
HOLD=float(S_.get('hold',0.8))   # seconds a player is shown either side of a keyframe next to a gap
def ease(u): return u*u*(3-2*u)
def at(path,t,lin=False):
    if path is None: return None
    t=min(max(t,TK[0]),TK[-1]); j=int(np.clip(np.searchsorted(TK,t,side='right')-1,0,len(TK)-2))
    a,b=path[j],path[j+1]
    if a is None and b is None: return None
    if a is None: return np.array(b,float) if TK[j+1]-t<=HOLD else None   # appears: show from just before its keyframe
    if b is None: return np.array(a,float) if t-TK[j]<=HOLD else None     # leaves: hold briefly after its keyframe
    u=(t-TK[j])/(TK[j+1]-TK[j]); u=u if lin else ease(u); return np.array(a,float)+(np.array(b,float)-np.array(a,float))*u
SS=2; S=6.6*SS; PW=int((XMAX+3)*S); PH=int(W*S); MX=46*SS; MY=58*SS; RW=PW+MX+30*SS; RH=MY+PH+64*SS
NAVY=(11,26,42); ST1=(31,90,69); ST2=(35,97,75); LN=(205,226,215); LBL=(143,179,200); TXT=(240,244,240); BALL=(255,214,80)
fB=lambda s:ImageFont.truetype(FB,int(s*SS)); fM=lambda s:ImageFont.truetype(FMd,int(s*SS))
def mp(p):
    x=(p[0]+3)*S; x=PW-x if RIGHT else x; return (MX+x, MY+(W-p[1])*S)
def base():
    im=Image.new('RGB',(RW,RH),NAVY); d=ImageDraw.Draw(im); n=11
    for j in range(n): d.rectangle([MX+PW*j/n,MY,MX+PW*(j+1)/n,MY+PH],fill=ST1 if j%2 else ST2)
    for x,name in [(0,None),(13,'13m'),(20,'20m'),(45,'45m'),(65,'65m')]:
        if x>XMAX: continue
        a=mp((x,W)); b=mp((x,0)); d.line([a,b],fill=LN,width=(3 if x==0 else 2)*SS)
        if name: w=d.textlength(name,font=fM(12)); d.text((a[0]-w/2,a[1]-22*SS),name,font=fM(12),fill=LBL)
    for x,name in [(float(P.get('length',145))-65,'65m'),(float(P.get('length',145))-45,'45m')]:   # the other half's lines
        if x<=XMAX and x>66: a=mp((x,W)); b=mp((x,0)); d.line([a,b],fill=LN,width=2*SS); w=d.textlength(name,font=fM(12)); d.text((a[0]-w/2,a[1]-22*SS),name,font=fM(12),fill=LBL)
    d.line([mp((0,W)),mp((XMAX,W))],fill=LN,width=3*SS); d.line([mp((0,0)),mp((XMAX,0))],fill=LN,width=3*SS)
    for dep,hw in ((4.5,7),(13,9.5)):
        a=mp((0,GY+hw)); b=mp((dep,GY-hw)); d.rectangle([min(a[0],b[0]),a[1],max(a[0],b[0]),b[1]],outline=LN,width=2*SS)
    # 40m arc (two-point line; a kickout must clear it), centred on the goal
    gx_,gy_=mp((0,GY)); r=40*S; d.arc([gx_-r,gy_-r,gx_+r,gy_+r],90 if RIGHT else 270,270 if RIGHT else 90,fill=LN,width=2*SS)
    ax,ay=mp((40,GY)); w=d.textlength('40m',font=fM(11)); d.text((ax-w-6*SS if RIGHT else ax+6*SS,ay-8*SS),'40m',font=fM(11),fill=LBL)
    Lh=float(P.get('length',145))/2
    if Lh<=XMAX:
        a=mp((Lh,W)); b=mp((Lh,0)); yy=a[1]
        while yy<b[1]: d.line([a[0],yy,a[0],min(yy+9*SS,b[1])],fill=LN,width=2*SS); yy+=16*SS
        w=d.textlength('Half',font=fM(12)); d.text((a[0]-w/2,a[1]-22*SS),'Half',font=fM(12),fill=LBL)
    cx,cy=mp((20,GY)); r=13*S; d.arc([cx-r,cy-r,cx+r,cy+r],90 if RIGHT else 270,270 if RIGHT else 90,fill=LN,width=2*SS)
    gx,g0=mp((0,GY+3.25)); _,g1=mp((0,GY-3.25)); d.rectangle([gx,g0,gx+6*SS,g1] if RIGHT else [gx-6*SS,g0,gx,g1],outline=TXT,width=3*SS)
    d.text((MX,18*SS),'FAR SIDE',font=fB(11),fill=LBL); d.text((MX,MY+PH+10*SS),'CAMERA SIDE',font=fB(11),fill=LBL)
    att=S_.get('attack_label')
    if S_.get('direction'):   # 'away' (kickout) or 'toward' (attack on this goal): arrow drawn to match the map
        away=S_['direction']=='away'; arrow='\u2192' if (away!=RIGHT) else '\u2190'
        lab=S_.get('direction_label','').upper(); att=(lab+' '+arrow) if arrow=='\u2192' else (arrow+' '+lab)
    if att: w=d.textlength(att,font=fB(12)); d.text((MX+PW-w,18*SS),att,font=fB(12),fill=(110,190,240))
    return im
BASE=base(); TEAMS={k:(hexc(v['draw']),v.get('keeper',False)) for k,v in S_['teams'].items()}
VW,VH=960,540; HDR=64; CW=VW+RW//SS; CH=max(VH,RH//SS)+HDR
tmp=OUT+'.raw.mp4'; out=cv2.VideoWriter(tmp,cv2.VideoWriter_fourcc(*'mp4v'),FPS,(CW,CH))
f1=ImageFont.truetype(FB,30); f2=ImageFont.truetype(FMd,16); f3=ImageFont.truetype(FB,22); f4=ImageFont.truetype(FB,17)
STILLS={int(t*FPS):t for t in S_.get('stills',[])}; ball=S_.get('ball')
for i in range(N):
    ok,fr=cap.read()
    if not ok: break
    t=i/FPS; im=BASE.copy(); d=ImageDraw.Draw(im,'RGBA'); elabels=[]
    for z in S_.get('zones',[]):
        if not z['t0']-0.4<=t<=z['t1']+0.4: continue
        k=min(1,(t-z['t0']+0.4)/0.4,(z['t1']+0.4-t)/0.4); col=TEAMS[z['team']][0]
        a=mp([z['x0'],z.get('y0',0)]); b=mp([z['x1'],z.get('y1',W)])
        box=[min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])]
        d.rectangle(box,fill=col+(int(46*k),),outline=col+(int(150*k),),width=2*SS)
        if z.get('label'):   # wrap the label to the band
            ly3=box[1]+5*SS; line=''
            for wd in z['label'].split():
                if line and d.textlength(line+' '+wd,font=fB(10))>box[2]-box[0]-12*SS: d.text((box[0]+6*SS,ly3),line,font=fB(10),fill=col+(int(235*k),)); ly3+=14*SS; line=''
                line=(line+' '+wd).strip()
            d.text((box[0]+6*SS,ly3),line,font=fB(10),fill=col+(int(235*k),))
    for e in S_.get('events',[]):
        if e['t']<=t<e['t']+e.get('dur',1.2)+e.get('keep',99):
            u=min(1,(t-e['t'])/max(e.get('dur',1.2),0.01)); a=np.array(mp(e['from'])); b=np.array(mp(e['to'])); b=a+(b-a)*u
            Lg=np.hypot(*(b-a)); v=(b-a)/max(Lg,1e-6); s=0
            while s<Lg: d.line([tuple(a+v*s),tuple(a+v*min(s+10*SS,Lg))],fill=BALL+(235,),width=3*SS); s+=18*SS
            if u>=1 and e.get('label'): elabels.append((b,e['label']))
    if ball:
        tr=[at(ball,t-k/10,True) for k in range(21)]; tr=[mp(p) for p in tr if p is not None]
        for k in range(len(tr)-1): d.line([tr[k],tr[k+1]],fill=BALL+(int(220*(1-k/20)),),width=3*SS)
    for p in S_['players']:
        q=at(p['path'],t)
        if q is None: continue
        col,_=TEAMS[p['team']]; x,y=mp(q); r=9*SS
        if p.get('estimated'):   # placed by rule or memory, not seen: faint ring
            d.ellipse([x-r,y-r,x+r,y+r],outline=col+(150,),width=2*SS); continue
        d.ellipse([x-r,y-r,x+r,y+r],fill=col+(255,),outline=NAVY+(255,),width=2*SS)
        if p.get('label'):
            tc=(20,20,20) if sum(col)>600 else (255,255,255); w=d.textlength(p['label'],font=fB(9)); d.text((x-w/2,y-6*SS),p['label'],font=fB(9),fill=tc)
    if ball:
        q=at(ball,t,True)
        if q is not None: bx,by=mp(q); r=5*SS; d.ellipse([bx-r,by-r,bx+r,by+r],fill=BALL,outline=NAVY,width=2*SS)
    for b,lab in elabels:   # after the dots so players never cover them
        w=d.textlength(lab,font=fM(12)); d.rounded_rectangle([b[0]+9*SS,b[1]-11*SS,b[0]+17*SS+w,b[1]+8*SS],4*SS,fill=NAVY+(200,)); d.text((b[0]+13*SS,b[1]-9*SS),lab,font=fM(12),fill=BALL)
    ly=RH-22*SS; lx=MX+150*SS
    for name,(col,_) in TEAMS.items():
        r=7*SS; d.ellipse([lx,ly-r,lx+2*r,ly+r],fill=col); d.text((lx+2*r+8*SS,ly-9*SS),name,font=fM(13),fill=TXT); lx+=int(d.textlength(name,font=fM(13)))+2*r+26*SS
    if ball: r=5*SS; d.ellipse([lx,ly-r,lx+2*r,ly+r],fill=BALL); d.text((lx+2*r+8*SS,ly-9*SS),'Ball',font=fM(13),fill=TXT); lx+=int(d.textlength('Ball',font=fM(13)))+2*r+26*SS
    if any(p.get('estimated') for p in S_['players']):
        r=7*SS; d.ellipse([lx,ly-r,lx+2*r,ly+r],outline=(200,210,205,170),width=2*SS); d.text((lx+2*r+8*SS,ly-9*SS),'Out of shot',font=fM(13),fill=TXT)
    m=np.array(im.resize((RW//SS,RH//SS),Image.LANCZOS))[:,:,::-1]
    canvas=np.full((CH,CW,3),NAVY[::-1],np.uint8); canvas[HDR:HDR+VH,:VW]=cv2.resize(fr,(VW,VH)); canvas[HDR:HDR+m.shape[0],VW:]=m
    pim=Image.fromarray(canvas[:,:,::-1]); pd=ImageDraw.Draw(pim)
    ph=[x for x in S_.get('phases',[]) if t>=x[0]]
    pd.text((18,14),S_.get('title',''),font=f1,fill=TXT); tw=pd.textlength(S_.get('title',''),font=f1)
    pd.text((18+tw+16,24),S_.get('subtitle',''),font=f2,fill=LBL)
    if ph:
        name,pc=ph[-1][1],hexc(ph[-1][2]); w=pd.textlength(name,font=f3); pd.text((CW-70-w,20),name,font=f3,fill=pc)
    pd.text((CW-54,24),'%.0fs'%t,font=f2,fill=LBL)
    if ph and len(ph[-1])>3 and ph[-1][3]:
        cy=HDR+VH+16; pd.rounded_rectangle([18,cy,VW-18,cy+66],10,fill=(20,36,52),outline=hexc(ph[-1][2]))
        pd.text((34,cy+10),ph[-1][1],font=f4,fill=hexc(ph[-1][2]))
        words=ph[-1][3].split(); line=''; ly2=cy+36
        for wd in words:   # wrap the read to the card
            if pd.textlength(line+' '+wd,font=f2)>VW-70: pd.text((34,ly2),line.strip(),font=f2,fill=TXT); ly2+=20; line=''
            line+=' '+wd
        pd.text((34,ly2),line.strip(),font=f2,fill=TXT)
    oc=S_.get('outcome')
    if oc and oc['t']<=t<=oc.get('t1',1e9):
        rc={'won':(96,200,130),'lost':(240,120,110)}.get(oc.get('result'),(245,197,66))
        txt=oc['text']; w=pd.textlength(txt,font=f4)
        bx=18; by=HDR+VH-52; pd.rounded_rectangle([bx,by,bx+w+42,by+36],8,fill=(11,22,34))
        pd.ellipse([bx+12,by+12,bx+24,by+24],fill=rc); pd.text((bx+32,by+8),txt,font=f4,fill=TXT)
    frame=np.ascontiguousarray(np.array(pim)[:,:,::-1]); out.write(frame)
    if i in STILLS: cv2.imwrite(OUT.rsplit('.',1)[0]+'_%.1fs.png'%STILLS[i],frame)
out.release()
subprocess.run(['ffmpeg','-v','error','-y','-i',tmp,'-c:v','libx264','-pix_fmt','yuv420p','-crf','22','-movflags','+faststart',OUT],check=True); os.remove(tmp)
print('wrote',OUT)

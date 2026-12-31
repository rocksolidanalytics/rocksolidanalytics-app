"""Check a spec against the Gaelic football kickout rules (2025 changes, kept for 2026), and
optionally fix what can be fixed safely.  render.py runs this and refuses to render on errors.
usage: python3 check_rules.py SPEC.json [--fix]
Needs in the spec:  "set_piece": {"type": "kickout", "t": 9.05, "team": "White"}
  (t = moment of the kick in clip seconds; team = the side taking it, whose goal the map shows)
Rules (confirmed by the user):
  1 kicked from the centre of the 20m line            -> keeper and kick origin at (20, W/2)
  2 must travel beyond the 20m line and the 40m arc   -> landing x > 20 and > 40 m from goal centre
  3 every other player at least 13 m from the keeper  -> checked at the kick moment
  4 each team keeps >= 4 in its own half (keeper may count) and >= 3 outfield in the other half
  Players MAY stand inside the 40m arc (and behind the 20m line) if they are 13 m away.
--fix: snaps the keeper and the kick origin to the 20m spot and moves anyone inside 13 m out to
13.5 m along the line from the keeper (each move is printed: check it is right)."""
import sys,json,numpy as np
def ease(u): return u*u*(3-2*u)
def at(times,path,t):
    j=int(np.clip(np.searchsorted(times,t,side='right')-1,0,len(times)-2)); a,b=path[j],path[j+1]
    if a is None or b is None: return None if (a is None and b is None) else np.array(a or b,float)
    u=ease((t-times[j])/(times[j+1]-times[j])); return np.array(a,float)+(np.array(b,float)-np.array(a,float))*u
def check(S,fix=False):
    errs=[]; notes=[]; sp=S.get('set_piece')
    if not sp or sp.get('type')!='kickout': return errs,['no kickout set_piece in spec: rules not checked']
    P=S['pitch']; W=float(P['width']); L=float(P['length']); spot=np.array([20.0,W/2]); t=float(sp['t']); TK=[float(x) for x in S['times']]
    if t not in TK:   # the kick moment must be a keyframe, so positions there are exact
        errs.append('the kick moment t=%.2f must be one of the keyframe times'%t); return errs,notes
    k=TK.index(t)
    kteam=sp['team']; keepers=[p for p in S['players'] if S['teams'][p['team']].get('keeper') and p['team'].startswith(kteam)]
    if not keepers: errs.append('no keeper for %s: add a player in the "%s GK" team'%(kteam,kteam)); return errs,notes
    gk=keepers[0]
    if gk['path'][k] is None or np.hypot(*(np.array(gk['path'][k])-spot))>1.0:
        if fix: notes.append('keeper moved to the 20m spot %s at the kick (was %s)'%(spot.round(1).tolist(),gk['path'][k])); gk['path'][k]=spot.round(2).tolist()
        else: errs.append('rule 1: keeper must be at the centre of the 20m line %s at the kick, is at %s'%(spot.round(1).tolist(),gk['path'][k]))
    kicks=[e for e in S.get('events',[]) if abs(e['t']-t)<0.5]
    if not kicks: errs.append('rule 2: add the kick delivery as an event at t=%.2f (from the 20m spot to the landing)'%t)
    for e in kicks:
        if np.hypot(*(np.array(e['from'])-spot))>1.0:
            if fix: notes.append('kick origin snapped to the 20m spot'); e['from']=spot.round(2).tolist()
            else: errs.append('rule 1: kick must start at %s, starts at %s'%(spot.round(1).tolist(),e['from']))
        lx,ly=e['to']
        if lx<=20 or np.hypot(lx,ly-W/2)<=40: errs.append('rule 2: landing %s is not beyond the 20m line and the 40m arc'%e['to'])
    if S.get('ball') and S['ball'][k] is not None and np.hypot(*(np.array(S['ball'][k])-spot))>1.0:
        if fix: S['ball'][k]=spot.round(2).tolist(); notes.append('ball snapped to the 20m spot at the kick')
        else: errs.append('rule 1: ball must be on the 20m spot at the kick')
    g=np.array(gk['path'][k] if gk['path'][k] is not None else spot,float)
    for p in S['players']:
        if p is gk or p['path'][k] is None: continue
        q=np.array(p['path'][k],float); d=np.hypot(*(q-g))
        if d<13:
            if fix:
                v=(q-g)/max(d,1e-6) if d>0.1 else np.array([1.0,0]); new=(g+v*13.5).round(1)
                new[1]=np.clip(new[1],0.5,W-0.5); notes.append('rule 3: %s moved from %s to %s (was %.1f m from keeper)'%(p['id'],q.round(1).tolist(),new.tolist(),d)); p['path'][k]=new.tolist()
            else: errs.append('rule 3: %s is %.1f m from the keeper at the kick (must be 13 m or more)'%(p['id'],d))
    # not rules, but the usual mistakes, checked through the whole set-up (every 0.1 s up to the kick):
    # the keeper tracked twice (his kit read as an outfield colour), umpires (white coats on the end line
    # by the posts) measured several metres out, people behind the far sideline landing on it
    flagged=set()
    for tt in np.arange(TK[0],t+1e-6,0.1):
        g_t=at(TK,gk['path'],tt)
        for p in S['players']:
            if p is gk or p.get('estimated'): continue
            q=at(TK,p['path'],tt)
            if q is None: continue
            def flag(kind,msg):
                if (p['id'],kind) not in flagged: flagged.add((p['id'],kind)); notes.append('CHECK %s at %.1fs %s: %s'%(p['id'],tt,q.round(1).tolist(),msg))
            if g_t is not None and np.hypot(*(q-g_t))<4: flag('dup','within 4 m of the keeper: is it the keeper tracked twice?')
            if q[0]<20: flag('20','inside the 20m line before the kick: a goal umpire or steward?')
            elif np.hypot(q[0],q[1]-W/2)<40: flag('arc','inside the 40m arc before the kick: allowed, but confirm it is a player (ask the user if unsure)')
            if q[1]>W-6: flag('side','near the far sideline: a sub, steward or someone walking behind the pitch?')
    isk=lambda p:S['teams'][p['team']].get('keeper',False)
    for base in sorted({p['team'].replace(' GK','') for p in S['players']}):
        known=[(p,np.array(p['path'][k],float)) for p in S['players'] if p['team'].replace(' GK','')==base and p['path'][k] is not None]
        if base==kteam: own_n=sum(q[0]<L/2 for _,q in known); other=sum(q[0]>=L/2 and not isk(p) for p,q in known)
        else: own_n=sum(q[0]>=L/2 for _,q in known)+1; other=sum(q[0]<L/2 and not isk(p) for p,q in known)   # +1: their keeper at the far goal
        msg='rule 4 %s: %d in own half (need 4), %d outfield in the other half (need 3)'%(base,own_n,other)
        if own_n>=4 and other>=3: continue
        if len(known)>=14: errs.append(msg)
        else: notes.append(msg+'; only %d of 15 placed, so it cannot be judged. If the rule forces players into a half you cannot see, add them as out-of-shot markers ("estimated": true)'%len(known))
    return errs,notes
if __name__=='__main__':
    S=json.load(open(sys.argv[1])); fix='--fix' in sys.argv
    errs,notes=check(S,fix)
    for n in notes: print('note:',n)
    for e in errs: print('ERROR:',e)
    if fix: json.dump(S,open(sys.argv[1],'w'),indent=1); print('spec updated')
    print('RULES OK' if not errs else 'RULES FAILED (%d)'%len(errs)); sys.exit(1 if errs else 0)

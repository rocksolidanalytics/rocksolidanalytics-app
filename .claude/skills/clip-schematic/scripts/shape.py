"""Measure each team's shape at a moment, to ground the set-up description in numbers.
usage: python3 shape.py SPEC.json T [T2 ...]
Per team (seen players only, keeper excluded): how many, how deep (nearest and furthest from the
kicking team's goal), how wide, the average gap to the nearest team-mate, and for the team not
kicking, how tightly they mark: the average distance from each opponent to the nearest marker.
Rough guide for a kickout press (say it plainly, and say how many players the camera saw):
  man-to-man      most kicking-team players have a marker within ~5 m
  zonal press     markers further off (8 m+) but sitting in a band, gaps even (~10-15 m)
  pushed up       the band starts at or inside the 45; dropped off: it starts beyond the 65"""
import sys,json,numpy as np
sys.path.insert(0,__import__('os').path.dirname(__file__)); from check_rules import at
S=json.load(open(sys.argv[1])); TK=[float(t) for t in S['times']]; kick=(S.get('set_piece') or {}).get('team')
for t in map(float,sys.argv[2:]):
    print('t=%.2fs'%t); pos={}
    for p in S['players']:
        if p.get('estimated') or S['teams'][p['team']].get('keeper'): continue
        q=at(TK,p['path'],t)
        if q is not None: pos.setdefault(p['team'],[]).append(q)
    for team,P in pos.items():
        P=np.array(P); n=len(P)
        gaps=[np.sort(np.hypot(*(P-q).T))[1] for q in P] if n>1 else [np.nan]
        print('  %-6s seen %2d  depth %4.0f-%3.0f m  width %3.0f m  avg gap to team-mate %4.1f m'%(team,n,P[:,0].min(),P[:,0].max(),np.ptp(P[:,1]),np.mean(gaps)))
    if kick and kick in pos:
        for team,P in pos.items():
            if team==kick: continue
            d=[np.hypot(*(np.array(P)-q).T).min() for q in pos[kick]]
            print('  %s marking %s: nearest marker avg %.1f m, %d of %d within 5 m'%(team,kick,np.mean(d),sum(x<5 for x in d),len(d)))

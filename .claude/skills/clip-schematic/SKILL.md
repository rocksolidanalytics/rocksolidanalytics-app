---
name: clip-schematic
description: Use when the user shares a Gaelic football (or hurling/camogie) video clip and wants a tactical schematic of it - player positions on a pitch map played beside the clip, a kickout or puckout set-up, team shape, an attack or a turnover - or asks to "watch this clip", "map the players", "do the side-by-side", "track the set-up". Covers reading the play, calibrating the pitch from lines, flags and posts, tracking players, writing a keyframe spec and rendering the side-by-side video and stills.
---

# Clip schematic

The user uploads a match clip. You watch it and send back a **side-by-side video**: the clip on
the left, an animated schematic pitch on the right with a dot per player, the ball and a phase
label (SET-UP, KICKOUT, CONTEST; or BUILD-UP, TURNOVER, ATTACK, SAVE). Coaches use it to see team
shape at set pieces, such as kickouts, while the clip plays.

You are the analyst: you read the play, identify landmarks and players, pick the key moments,
judge what is right and fix what is wrong. The scripts do the measuring.

## What the user wants (from their feedback)

- **Schematic, not literal.** Dots glide between a few key moments and a player who is standing
  still stays still. Per-frame tracking that jitters, such as a keeper dot that wanders, was rejected.
  The reference they liked is a ChatGPT puckout review: a clean pitch, numbered or coloured dots, a
  dashed ball path and a clear outcome.
- **The map must face the same way as the camera.** Put the goal on the same side as in the video
  and the camera-side sideline at the bottom.
- **Approximate is fine, wrong is not.** Every dot should be in the right zone and on the right
  side of its marker. Label the method honestly in the subtitle.
- **They want the read, not only the dots.** Each phase gets a one-line description (how the
  opposition set up: man-to-man, zonal press, pushed up, dropped off), a shaded zone for the press,
  and an outcome tag (won or lost, clean or a break, where, how far). Back the read with numbers
  from `shape.py`. **Do not chase player numbers**: the user said they are not worth the time.
- **They do not want a manual tool.** The value is that you watch the clip and make the schematic.
  Do not ask them to place players.
- Read the play before naming it. One test clip that looked like a kickout was really an attack
  ending in a keeper save.

## The rules a map must obey (football kickouts, 2025 changes kept for 2026; confirmed by the user)

A map that breaks these is wrong however good the tracking is. `check_rules.py` enforces them, and
`render.py` refuses to render a kickout spec that fails.
1. **The kickout is taken from the centre of the 20m line.** At the kick, the keeper and ball are at
   (20, width/2). Never take the spot from tracking.
2. **The ball must travel beyond the 20m line and the 40m arc** (radius 40, centred on the goal)
   before a team-mate can play it. The landing is never inside the arc.
3. **Every other player is at least 13 m from the keeper when he kicks.** Players **may** stand inside
   the 40m arc and behind the 20m line if they are 13 m away.
4. **Each team keeps at least 4 in its own half** (the keeper may count) **and at least 3 outfield
   players in the opposition half.** If the camera cannot see a half, show the players this rule
   puts there as faint out-of-shot markers (`"estimated": true`) just past halfway, never as solid dots.

Every map draws the 40m arc, the D and halfway (when in range). If the user names other rules,
add them here and to `check_rules.py`.

## Hard-won lessons

1. **Eyeballing positions off the raw frame is not good enough.** In a test against measured
   positions, by-eye guesses on an angled wide shot were **10 to 30 m out**, because depth is badly
   compressed. Always work on frames with the pitch grid drawn on them (`review_*.jpg` from
   `positions.py` or `check_*.jpg` from `calib.py`). Read positions relative to the drawn lines,
   never from the picture alone.
2. **Calibration needs at least 4 ground landmarks, well spread.** These include post bases, sideline
   flag bases, line ends where they meet a sideline, line crossings and the D apex. Painted lines
   used as lines (13, 20, 45, 65, halfway, the sidelines) add a lot of strength. Goalposts on their
   own plus a short arc failed.
3. **Sideline flags mark the lines** (13, 20, 45, 65, and sometimes halfway) on both sidelines. You
   often cannot tell which flag is which. Try each reading, compare the overall error printed by
   `calib.py`, and keep the one whose `check_*.jpg` overlay sits on the painted lines **in every
   check frame**, not just one.
4. **Low pitch-side cameras are the hard case.** Few lines are visible and the far side is
   compressed. The camera can also move between clips, even with the same camera operator at the
   same ground, so never reuse one clip's calibration on another without checking the overlays.
5. **Camera motion drifts on long pans and zooms**: by about 15 m at the end of the first test clip.
   `refine.py` fixes this by snapping to the painted lines in every frame. Always run it, and check
   `refined_*.jpg` at the start, middle and end. If it cannot lock on because there are too few
   lines in view, add landmarks from the late frames to `calib.py`.
6. **The detector misses distant keepers, or counts them twice.** It also picks up stewards in bibs,
   umpires, subs, crowd and the referee. In the first clip the keeper, walking back to place the
   ball, was tracked as a "White player" inside the arc, because his yellow top was read as white.
   That put the same man on the map twice. Remove non-players and give the keeper one dot of his own.
   He usually moves very little, so keep him steady between keyframes unless he clearly moves.
   Check every keyframe of the set-up, not just the kick: the user spotted this one in the first
   seconds. `check_rules.py` scans the whole set-up every 0.1 s.
7. **Not everyone in a kit-coloured top is a player, and not every still figure is a bystander.**
   In the first clip, two "White players" inside the 20m line were the **goal umpires**. They wear
   white coats and stand on the end line by the posts, but the far-end depth error put them 11 m
   out. A man walking behind the far sideline was also picked up. On the other hand, a real White
   player standing still on the far side, on the arc, was wrongly removed as that walker and had to
   be put back. Before keeping or removing anyone near a line, zoom on them across several frames
   (`zoom.py`). Look for a jersey or a coat, whether they are on the grass or beyond the line, and
   which way they face. At a kickout, be suspicious of anyone inside the 20m line or the 40m arc;
   `check_rules.py` prints CHECK lines for them. Someone measured within about a metre of the arc
   could be either side of it: look at the clip and ask the user if it matters.
8. **Panned Veo footage drifts more than a normal camera**, because the view is cut out of a wide
   panorama and one flat mapping cannot cover the whole pan. In the first Veo clip, a fit that mixed
   landmarks from several frames was about 30 px out by the end. Read **all** the landmarks from one
   frame that shows the most markings (the `chain.py` reference frame), add the **40m arc and the D**
   as `arcs`, and let `refine.py` carry the fit to the other frames. On that clip the arcs cut the
   error at the far end of the pan from 21 px to 2.5 px.
9. **The tip of the D or the 40m arc on screen is not its apex.** From an angle, the leftmost or
   rightmost pixel of the curve is a different point. Do not enter it as the (33, width/2) or
   (40, width/2) landmark. Put points along the curve in `arcs`; use the corner where the D meets the
   20m line, (20, width/2 ± 13), as a point.
10. **Do not call a shot's height or result from a distant view.** In that clip a shot read as "low",
   with players bunched in the goalmouth, was a point over the bar. If the ball is not seen crossing,
   say the result is unclear and ask, or use the match data.
11. **TV coverage is a different job from one continuous clip.** It has cuts, close-ups and replays, and
    chaining frames across a cut drifts badly. The main camera sits at one fixed spot, so solve that spot
    once and only pan, tilt and zoom per frame: use **Route B** below. Map live wide shots only; keep the
    close-ups in the video while the dots glide between the wide shots either side.
12. **After a close-up, do not assume a player is the same man.** Give him a new label unless a shirt
    number or an unbroken view links him. Close-ups are the best place to read who has the ball.
13. **The far sideline can snap to the bottom of the ad boards**, about 2 m out, while the printed fit still
    looks good. Zoom in on the far side in `camcheck_shot*.jpg`. If it sits on the board, list the shot in
    `strict_shots`.
14. **When the clip cannot be calibrated**, fall back to placing players by eye. Anchor every player
   to what you can see: posts, a line, the D, a flag, other players. Set the subtitle to
   "schematic · positions estimated by eye" and tell the user that this clip could not be measured.

## Setup (once per session)

```bash
python3 -c "import ultralytics, cv2, scipy, PIL" 2>/dev/null || pip install -q ultralytics opencv-python-headless scipy pillow
which ffmpeg
```
Work in the scratchpad, using one work directory per clip. **First copy the clip into that work
directory** and use the copy: the uploads folder can be refreshed mid-session.
`track.py` downloads `yolov8s.pt`, about 22 MB, into the current directory on its first run.
**Never commit clips, outputs, club names or player names: this repository is public.** Send results
with SendUserFile.

`S=.claude/skills/clip-schematic/scripts` (inside the app repository), `V=<clip>`, `WD=<workdir>`.

## Workflow

### 1. Watch the clip
```bash
ffprobe -v error -show_entries stream=width,height,r_frame_rate,nb_frames -of csv=p=0 "$V"
python3 $S/sheet.py "$V" $WD/over.jpg 0 <duration> 0.67 4 scale=480   # whole clip
python3 $S/sheet.py "$V" $WD/k.jpg <t0> 3 5 2                          # around a key moment
```
Write down:
- which end the play is at, and which side of the video the goal is on;
- the kit colours and the keeper's colour;
- what happens and when;
- the key moments: settled set-up, strike, ball in flight, first contact or break, outcome;
- which frame shows the most pitch markings. That frame becomes the reference.

**Then choose a route.**
- **Route A (steps 2 to 5):** one continuous clip, such as Veo or a hand-held camera.
- **Route B (below, in place of steps 2 to 5's measuring):** TV or any fixed camera that pans and zooms, or any
  clip with cuts. It takes about a minute to compute. Veo follow-cam pictures are cut from a panorama, so use Route A.

### Route B: fixed camera with cuts
```bash
python3 $S/shots.py "$V" $WD mask=0,0,52,38 mask=160,28,372,54   # masks: score bug, clock, channel logo
```
1. **Pick the shots.** Look at `shots.jpg`. In `shots.json` set `"use": false` on close-ups, replays, crowd shots and
   any shot from another camera. Slow dissolves are not detected: split those shots by hand. For a long clip, trim
   to the live passage first. If the clip holds several plays, treat each as its own clip and work folder.
2. **Landmarks.** Read one clear frame in **every** used shot with `zoom.py`, and write `landmarks.json` (format in
   the `fixedcam.py` docstring). Mostly read lines, two or three points along each. Put the arcs, D and
   sidelines on the best frame. Lines from the other half let it solve the length.
```bash
python3 $S/fixedcam.py $WD $WD/landmarks.json
python3 $S/blobs.py $WD $WD/teams.json          # kit rules: light, dark, blue, red, yellow
python3 $S/review.py $WD $WD/r1.jpg 0.1 2.0 3.7  # add "grid" to draw the pitch lines
```
3. **Check the camera.** Most starts should agree, landmark errors should be under about 8 px, and the lines should sit
   on the paint in every `camcheck_shot*.jpg`. A normal result is 85% or more of line points within 2.5 px.
4. **Place the players.** Choose 12 to 20 key moments for 30 seconds of play. On the `review.py` sheets, read every
   player's feet in clip pixels and write `places.txt` (format in the `place.py` docstring), including anyone
   without a box. `blobs.py` is only a draft: it misses small far-off players, merges pairs, and can box painted
   letters. If both teams wear dark kits, it cannot tell them apart.
```bash
python3 $S/place.py $WD $WD/places.txt           # -> places.json: times and players for spec.json
```
   Anyone flagged TOO FAST is nearly always two players swapped. Fix the ids, not the numbers.
5. **Build the spec** from `places.json`, following step 5's rules and read, then render (step 6). Label only the players
   who handle the ball (A, B, C), so the read can say "A to B". Pixels are read at the feet: if the keeper
   and ball at a kickout are not in view at the strike, put them on the spot and say so.

### 2. Camera motion (Route A)
```bash
python3 $S/chain.py "$V" $WD <REF_FRAME> mask=0,0,70,32   # mask any score bug or overlay
```
If the weakest link is under about 40 inliers, there is a cut: use Route B, or trim to one shot with ffmpeg.

### 3. Calibrate the pitch
- **Pitch coordinates:** metres. x runs out from the goal line of the end being shown, and y runs
  from the camera-side sideline. The goal is centred at y = width/2, with posts at width/2 ± 3.25.
  The lines are at 13, 20, 45 and 65 m from each end, plus halfway. The D is radius 13, centred on
  the 20 m line, with its apex at (33, width/2). If the size is unknown, use 145 × 88; a typical
  pitch is 130–145 by 80–90.
- **Reading landmarks:** use `python3 $S/zoom.py "$V" $WD/z.jpg FRAME x0 y0 x1 y1 3` to read exact
  pixel coordinates off the rulers. Use the **base** of a post or flag, where it meets the grass.
- **Fitting:** write `$WD/landmarks.json` (format in the `calib.py` docstring, including the
  `check` frames), then run `python3 $S/calib.py $WD $WD/landmarks.json`.
- **Arcs:** if the 40m arc or the D is painted and visible, read 5 to 8 points along each and add
  them under `arcs`. They have a fixed radius and are centred on the goal, so they give true scale.
  `refine.py` then snaps to them in every frame as well. Leave `arcs` out if they are not painted.
- **Unknown width:** with an arc and a sideline in the landmarks, set `"fit_width": true` and
  `calib.py` solves the width and saves it to `landmarks.json`. Treat it as good to a few metres. A
  result well outside 80–90 means a misread landmark.
- **Checking:** look at every `check_*.jpg`. The magenta lines must sit on the painted lines and
  posts across the whole clip. Each landmark's error should be under about 8 px. A big error on one
  landmark usually means a misread or a wrong line identity. Try the alternatives and keep the best.
  If you cannot get a good overlay, go to the by-eye fallback (lesson 14).

### 4. Track, refine, colours
```bash
cd $WD && python3 $S/track.py "$V" $WD      # 5-10 min on CPU: run it in the background
python3 $S/refine.py $WD 60,270,400,600     # snaps the pitch onto the painted lines frame by frame
python3 $S/colours.py $WD 5                 # after calib: only people on the pitch are clustered
```
Look at the `refined_*.jpg` images. The lines should sit on the paint in every one; this step
fixes the zoom drift that `check_*.jpg` shows late in a clip. Look at `colours.jpg` and name the
clusters. A team often splits into two shades, in sun and in shade: list both. Then write
`$WD/teams.json` (format in the `positions.py` docstring). Name teams by kit colour, such as "Blue"
or "White", unless the user names them. Put the referee and stewards under `ignore`.

### 5. Draft positions at the key moments
```bash
python3 $S/positions.py $WD $WD/teams.json 0 4.5 7.0 8.9 9.6 10.5 13.4
```
The draft joins broken tracks across key moments. It also moves people on a sideline or the end
line, usually subs, crowd and umpires, into `set_aside_edge_people`; check that no real player was
moved there. Read each `review_<t>.jpg`, which shows every person boxed with an id, a team and
pitch metres. Expect to tidy up: in the first test the draft had 35 "players", including stray
fragments and subs near the far sideline. Edit `draft_spec.json` into `spec.json`:
- delete non-players, fix wrong teams, and merge ids that are one player (keep one path);
- add players the camera did not see. If someone was in view earlier, keep them near their last
  position. Otherwise leave them out rather than invent them. A schematic of the visible players is
  fine;
- **add the keeper.** The detector usually misses him. Read his position off a review image, against
  the drawn lines, and keep it steady;
- remove jitter: if a player moved less than about 2 m between keyframes, copy the same position;
- for a kickout, make the kick moment one of the keyframe times. Add
  `"set_piece": {"type": "kickout", "t": <kick s>, "team": "<kicking team>"}`, the kick delivery
  `event` from the 20m spot to the landing, and the ball path;
- set `direction` (`"away"` for a kickout, `"toward"` for an attack on the goal shown) and
  `direction_label`, plus the phases, title and `stills`; delete `set_aside_edge_people`;
- run `python3 $S/check_rules.py $WD/spec.json`. `--fix` snaps the keeper and kick to the spot
  and pushes anyone inside 13 m out to 13.5 m. Read each printed move and check that it makes sense.
  A landing inside the 40m arc is an error to resolve by looking at the clip again. For the
  players-in-each-half rule, add out-of-shot markers for players the rule forces into an unseen half;
- if the user gives match data, such as the kickout landing or the shot location, use it for the
  ball and outcome.

**Write the read.** Run `shape.py` at a set-up keyframe and at the kick:
```bash
python3 $S/shape.py $WD/spec.json 7.0 9.05
```
It prints, per team, how many players were seen, how deep and wide they sit, the average gap to the
nearest team-mate, and how tightly the other team marks the kicking team. Then:
- **Name the set-up** from those numbers, with its guide in the script: man-to-man (most have a
  marker within about 5 m), zonal press (markers further off, in an even band), pushed up or dropped
  off (where the band starts). Say how many players the camera saw, because it is rarely all 30.
- **Add a 4th element to each phase:** a one-line read, written plainly with one number in it. For
  example, "Blue go man-to-man and push up to the arc: 4 of the 5 White players in shot have a marker
  within 5 m."
- **Add a `zones` band** for the press, from its nearest to its furthest player, during the set-up.
- **Add an `outcome`** when the ball is won: `result` is `won`, `lost` or `contested`, and the text
  says how (clean catch, break, foul), where and how far. Take it from the match data (below). If
  there is none and you can't see who won, tag it `contested` and **ask the user**. Never guess a
  winner.

**Take the outcome from the match data when there is any.** The user tags every kickout in the
app, and their outcome is more reliable than your read of a far-side contest. Ask which match and
which kickout (for example "our first kickout v X in the championship"). Then look it up read-only
with the Supabase connector (project `grwihhxbwfcwpvyqpdkr`):
```sql
set statement_timeout = '20s';
-- find the match: club name and opponent as the user gives them
select m.id, m.date, m.competition, m.opponent from matches m join clubs c on c.id = m.club_id
where c.name ilike '%<club>%' and m.opponent ilike '%<opponent>%' order by m.date;
-- the kickouts in order; team 'us' is the club, 'opp' the opponent
select period, time_text, team, outcome, x, y, video_ts,
       row_number() over (partition by team order by period, seq) as n
from events where match_id = '<id>' and event_type = 'Kickout' order by period, seq;
```
- **Outcomes** are values such as Won clean, Lost clean, Break won and Break lost.
- **Coordinates:** `x` runs along the pitch (0 to 1, end to end) and `y` across it, from the far
  side in the clips seen so far. The kicking goal is at the end (0 or 1) nearer that team's kickouts
  in that half. Metres from the kicking goal are `x * L` or `(1 - x) * L`. Across from the camera
  side, the value is `W - y * W`; check that against the clip.
- **The tagged spot can be where the break was won, not where the ball landed.** In the first test,
  the tag was 2 m out across the pitch but 19 m nearer goal than the measured landing, because the
  ball spilled back. Show both: your measured landing and the tag, labelled "(tagged)".
- **If several matches fit**, or no kickout is tagged, tell the user what you found and ask.
- Never write club names, match ids or player names into the repo; keep them in the work folder.

Use 6 to 12 keyframes, placed where the shape changes. More keyframes make it look literal again.
A player known at only one keyframe is shown for `hold` seconds (default 0.8) either side of it.

### 6. Render and check
```bash
python3 $S/render.py $WD/spec.json $WD/out.mp4
```
Open the stills it writes (`out_<t>s.png`) and compare each one with the video beside it. Check:
- the kickout rules above are visibly true at the kick still;
- the right number of players per team;
- each dot is on the right side of the nearest line and of its marker;
- the keeper is steady;
- the phase label and its read are right, and the outcome matches what happens;
- no label runs off its band or is covered by dots.

Fix the spec and re-render until it reads correctly.

### 7. Deliver
Send the mp4 and one or two stills, using SendUserFile. In a few lines, tell the user:
- what happens in the clip;
- what the map shows;
- how it was positioned: measured from the pitch lines (good to a few metres) or by eye (rough);
- anything uncertain, such as players off-camera or a guessed flag identity.

## Spec format (`render.py`)

```json
{
  "video": "/path/clip.mp4",
  "title": "Kickout set-up",
  "subtitle": "schematic · positions from pitch lines",
  "direction": "away", "direction_label": "Kickout",
  "set_piece": {"type": "kickout", "t": 9.05, "team": "White"},
  "pitch": {"length": 145, "width": 88, "goal_side": "left", "xmax": 74},
  "teams": {"Blue": {"draw": "#3b82f6"}, "White": {"draw": "#f6f7f5"},
            "White GK": {"draw": "#f5a532", "keeper": true}},
  "times": [0, 5, 9, 11.5],
  "players": [{"id": "B11", "team": "Blue", "label": "11", "path": [[48,52],[46,50],null,[32,44]]},
              {"id": "W_far1", "team": "White", "estimated": true, "path": [[77,40],[77,40],null,null]}],
  "ball": [[56,72],[50,68],[43,70],[38,64]],
  "phases": [[0, "SET-UP", "#6ebef0", "Blue go man-to-man and push up to the arc."],
             [9.0, "KICKOUT", "#f5c542", "White go long over the press to the far side, about 53 m."],
             [10.4, "CONTEST", "#f0786e", "Broken ball on the far side, just past the 65."]],
  "zones": [{"t0": 0, "t1": 9.0, "team": "Blue", "x0": 38, "x1": 61, "label": "Blue man-to-man 38-61m"}],
  "outcome": {"t": 12.6, "text": "Broken ball · far side · 53 m", "result": "contested"},
  "events": [{"t": 9.0, "dur": 1.4, "from": [20,44], "to": [69,63], "label": "Approx. landing"}],
  "stills": [8.9, 10.5]
}
```
- **Paths:** each `path` has one entry per `times` value. `null` hides the player for that keyframe
  gap. `ball` can be `null`.
- **`goal_side`:** the side of the video the goal is on. The map mirrors to match it, and the
  `direction` arrow follows. Do not hand-write arrows.
- **`estimated: true`** draws a faint ring labelled "Out of shot": for players placed by a rule or
  from memory, never seen at that moment.
- **`xmax`:** how much of the pitch to draw, in metres from the goal; 74 is about half a pitch. Past halfway, the
  other half's 65 and 45 are drawn too.
- **Long clips:** give an event `keep` (seconds its line stays after landing) and the outcome `t1` (when its tag
  goes), so an early kickout does not clutter the rest.
- **Phase reads** show in a card under the video. `zones` shade a band (all of the width unless `y0`
  and `y1` are given) and fade in and out. `outcome` shows as a tag on the video from `t`, with a
  green dot for `won`, red for `lost` and yellow for `contested`. All three are optional.
- **Colours used so far:** blue `#3b82f6`, white `#f6f7f5`, keeper orange `#f5a532`. Phase colours:
  set-up and build-up `#6ebef0`, kickout and turnover `#f5c542`, contest and attack `#f0786e`,
  outcome or save `#96dca0`.

An example spec, positioned by eye, is in `examples/attack_by_eye.json`.

## Scripts

| Script | Does |
|---|---|
| `sheet.py` | contact sheet with timestamps |
| `zoom.py` | enlarged crop with pixel rulers, for reading landmarks |
| `chain.py` | camera pan and zoom, so every frame maps to one reference frame (`H.npy`, `meta.json`) |
| `shots.py` | Route B: finds the cuts and shows each shot (`shots.json`, `shots.jpg`) |
| `fixedcam.py` | Route B: solves the camera's spot, the pitch size, and pan, tilt and zoom per frame (`cam.npz`) |
| `blobs.py` | Route B: finds players by kit colour (`people.json`) |
| `review.py` | Route B: labelled frames with pixel rulers, for reading positions |
| `place.py` | Route B: pixels to metres, speed check, players for the spec (`places.json`) |
| `cam.py` | Route B: shared helpers, not run directly |
| `calib.py` | fits the pitch to your landmarks, lines and arcs (`G.npy`), can solve the width, and draws check overlays |
| `refine.py` | per-frame snap of the pitch onto the painted lines and arcs, removing drift (`Gs.npy`) |
| `track.py` | YOLOv8 + ByteTrack people and ball detection with shirt colour (`tracks.json`) |
| `colours.py` | clusters kit colours and shows sample crops |
| `positions.py` | pitch positions per track, review images and `draft_spec.json` |
| `shape.py` | each team's depth, width, gaps and marking at a moment, to ground the set-up read |
| `check_rules.py` | kickout rules check, with `--fix` for safe snaps (render runs it too) |
| `render.py` | the side-by-side video and stills from a spec |

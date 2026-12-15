// Training (clubs.training): a player links their login to a squad name, reads the next
// session plan, checks in after the last session and sends feedback; management see the
// check-ins, plan a session, mark a knock fit, see attendance and add weekly sessions.
// Clubs without training switched on get no Training entry. All data is made up.
const L = require('./lib.js');
const H = 3600e3;
const iso = ms => new Date(Date.now() + ms).toISOString();
const PLAN = [{ name: 'Warm-up', desc: 'Dynamic warm-up', min: 12 }, { name: 'Breaking ball', desc: '3 v 3 under a long kickout', min: 15 }];
const sessions = () => [
  { id: 'ts1', club_id: L.C, starts_at: iso(-26 * H), minutes: 80, venue: 'Main pitch', focus: 'Kickouts', focus_note: '', plan: PLAN, show_plan: true, cancelled: false },
  { id: 'ts2', club_id: L.C, starts_at: iso(30 * H), minutes: 80, venue: 'Main pitch', focus: 'Win the break on our long kickouts', focus_note: 'We won 35% of them in the last 5 games.', plan: PLAN, show_plan: true, cancelled: false }];
function fx(role, extra) {
  const f = L.fixtures({ club: { training: true } });
  f.tables.profiles = [{ id: 'u1', club_id: L.C, role }];
  f.tables.training_sessions = sessions();
  Object.assign(f.rpc, extra || {});
  return f;
}
const writes = (p, t) => p.evaluate(t => (window.__rsaWrites || []).filter(x => x[0] === t).map(x => x[2]), t);
const tx = p => L.text(p);

module.exports = async function(t) {
  // A player not yet linked to a squad name.
  const squad = [{ id: 'p0', name: 'Sean Murphy' }, { id: 'p1', name: 'Ciaran Byrne' }];
  let f = fx('player', { training_me: { player: null, squad, sessions: sessions(), checkins: [], feedback: [] } });
  let r = await L.open({ fixtures: f }), p = r.page;
  t.ok('player: Training on Home', /Training/.test(await tx(p)) && /check in afterwards/.test(await tx(p)));
  await p.getByText('Training', { exact: true }).first().click(); await L.wait(p, 1200);
  t.ok('player: asked which squad name is theirs', /Which player are you\?/.test(await tx(p)));
  await p.locator('[data-tr-pick] button', { hasText: 'Ciaran Byrne' }).click(); await L.wait(p, 600);
  const link = (await writes(p, 'player_logins'))[0];
  t.ok('player: link saved for this login', link && link.user_id === 'u1' && link.player_id === 'p1', JSON.stringify(link));
  let s = await tx(p);
  t.ok('player: next session with its focus and plan', /Win the break on our long kickouts/.test(s) && /Breaking ball/.test(s) && (await p.locator('[data-tr-block]').count()) === 2, s.slice(0, 400));
  await L.clickTxt(p, '^CHECK IN$'); await L.wait(p, 400);
  t.ok('player: check-in for the last session', /How did you get on\?/.test(await tx(p)));
  await L.clickTxt(p, 'held back by a knock'); await L.wait(p, 200);
  t.ok('player: a knock asks where', /WHERE IS IT\?/.test(await tx(p)));
  await L.clickTxt(p, '^Head or concussion$'); await L.wait(p, 200);
  t.ok('player: concussion warning', /Possible concussion/.test(await tx(p)));
  await L.clickTxt(p, '^Calf$'); await L.clickTxt(p, '^Right$'); await L.wait(p, 200);
  await p.fill('[data-tr-checkin] textarea', 'Tight after the sprints');
  await L.clickTxt(p, '^Check in$'); await L.wait(p, 600);
  const ck = (await writes(p, 'training_checkins')).slice(-1)[0];
  t.ok('player: check-in saved', ck && ck.session_id === 'ts1' && ck.status === 'limited' && ck.area === 'Calf' && ck.side === 'Right' && ck.note === 'Tight after the sprints' && ck.user_id === 'u1', JSON.stringify(ck));
  t.ok('player: told only management see it', /Checked in/.test(await tx(p)) && /Only management see this/.test(await tx(p)));
  await p.click('[aria-label="4 out of 5"]'); await p.fill('[data-tr-feedback] textarea', 'Good intensity');
  await L.clickTxt(p, '^Send feedback$'); await L.wait(p, 600);
  const fb = (await writes(p, 'training_feedback')).slice(-1)[0];
  t.ok('player: feedback saved without name by default', fb && fb.rating === 4 && fb.comment === 'Good intensity' && fb.anon === true, JSON.stringify(fb));
  await L.clickTxt(p, '^MY SEASON$'); await L.wait(p, 300);
  t.ok('player: my season', /1 of 1 sessions/.test(await tx(p)) && /Held back by a knock/.test(await tx(p)));
  await L.shot(p, 'training_player');
  t.eq('player: no page errors', r.errors, []);
  await r.browser.close();

  // A player whose session plan is not shared sees only the time.
  f = fx('player', { training_me: { player: { id: 'p1', name: 'Ciaran Byrne' }, squad, sessions: sessions().map(x => Object.assign(x, { show_plan: false, plan: [], focus: null })), checkins: [], feedback: [] } });
  r = await L.open({ fixtures: f }); p = r.page;
  await p.getByText('Training', { exact: true }).first().click(); await L.wait(p, 1000);
  t.ok('player: hidden plan stays hidden', /have not shared the plan/.test(await tx(p)) && (await p.locator('[data-tr-block]').count()) === 0);
  await r.browser.close();

  // Management on an iPad: sidebar entry, check-ins, plan, knocks, attendance, sessions.
  const members = [{ user_id: 'a', role: 'player', player_id: 'p0', name: 'Sean Murphy', joined: '2026-09-01' }, { user_id: 'b', role: 'player', player_id: 'p1', name: 'Ciaran Byrne', joined: '2026-09-01' },
    { user_id: 'c', role: 'player', player_id: null, name: null, joined: '2026-10-02' }, { user_id: 'u1', role: 'analyst' }];
  const checkins = [{ id: 'k1', session_id: 'ts1', user_id: 'a', status: 'full' }, { id: 'k2', session_id: 'ts1', user_id: 'b', status: 'limited', area: 'Calf', side: 'Right', note: 'Tight after the sprints' }];
  f = fx('analyst', { training_admin: { members, checkins, feedback: [{ session_id: 'ts1', rating: 4, comment: 'Good intensity', name: null }, { session_id: 'ts1', rating: 3, comment: 'More shooting', name: 'Sean Murphy' }] } });
  r = await L.open({ fixtures: f, w: 1180, h: 820 }); p = r.page;
  t.ok('management: Training in the sidebar', (await p.locator('aside button[aria-label="Training"]').count()) === 1);
  await p.locator('aside button[aria-label="Training"]').click(); await L.wait(p, 1200);
  s = await tx(p);
  t.ok('management: check-in counts for the last session', /1\s*Trained fully/.test(s) && /1\s*Held back/.test(s) && /1\s*Not checked in/.test(s), s.slice(0, 500));
  t.ok('management: unlinked login shown as such', /Not linked/.test(s));
  await p.selectOption('select[aria-label="Correct check-in for Sean Murphy"]', 'missed'); await L.wait(p, 400);
  t.ok('management: can correct a check-in', (await writes(p, 'training_checkins')).some(x => x.user_id === 'a' && x.status === 'missed'));
  await L.clickTxt(p, '^SESSION PLAN$'); await L.wait(p, 400);
  await p.locator('[data-tr-plan]').waitFor();
  await L.clickTxt(p, '^\\+ Shooting ·'); await L.wait(p, 200);
  await L.clickTxt(p, '^Save plan$'); await L.wait(p, 500);
  const pl = (await writes(p, 'training_sessions')).slice(-1)[0];
  t.ok('management: plan saved with the added block', pl && Array.isArray(pl.plan) && pl.plan.length === 3 && pl.plan[2].name === 'Shooting' && pl.show_plan === true, JSON.stringify(pl));
  await L.clickTxt(p, '^KNOCKS$'); await L.wait(p, 300);
  t.ok('management: knock from the check-in', (await p.locator('[data-tr-knock="Ciaran Byrne"]').count()) === 1 && /Tight after the sprints/.test(await tx(p)));
  await L.clickTxt(p, '^Mark fit$'); await L.wait(p, 400);
  t.ok('management: mark fit clears it', (await writes(p, 'training_checkins')).some(x => x && x.cleared_at) && (await p.locator('[data-tr-knock]').count()) === 0);
  await L.clickTxt(p, '^ATTENDANCE$'); await L.wait(p, 300);
  s = await tx(p);
  t.ok('management: attendance and unlinked logins', /Attendance · 1 session/.test(s) && /LOGINS NOT LINKED/.test(s), s.slice(0, 600));
  await L.clickTxt(p, '^FEEDBACK$'); await L.wait(p, 300);
  s = await tx(p);
  t.ok('management: feedback with names only where given', /3\.5/.test(s) && /Good intensity/.test(s) && /More shooting” · Sean Murphy/.test(s), s.slice(0, 600));
  await L.clickTxt(p, '^SESSIONS$'); await L.wait(p, 300);
  await p.fill('input[aria-label="Date"]', '2027-01-05'); await p.fill('input[aria-label="Venue"]', 'Main pitch'); await p.fill('input[aria-label="Weeks"]', '4');
  await L.clickTxt(p, '^Add$'); await L.wait(p, 500);
  const add = (await writes(p, 'training_sessions')).slice(-1)[0];
  t.ok('management: weekly sessions added', Array.isArray(add) && add.length === 4 && new Date(add[1].starts_at) - new Date(add[0].starts_at) === 7 * 864e5 && add[0].venue === 'Main pitch', JSON.stringify(add).slice(0, 300));
  await L.shot(p, 'training_admin');
  t.eq('management: no page errors', r.errors, []);
  await r.browser.close();

  // A club without training gets no entry.
  r = await L.open({ fixtures: L.fixtures(), w: 1180, h: 820 }); p = r.page;
  t.ok('no training: no sidebar entry', (await p.locator('aside button[aria-label="Training"]').count()) === 0);
  await r.browser.close();
};

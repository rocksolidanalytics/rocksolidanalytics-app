// Training reminders: a player turns them on from Training (the phone's notification system is
// stood in for here), the subscription is saved against the club, they can be turned off, and a
// tapped reminder (the app opened at ?go=training) goes straight to Training. All data made up.
const L = require('./lib.js');
const H = 3600e3, iso = ms => new Date(Date.now() + ms).toISOString();
function fx() {
  const f = L.fixtures({ club: { training: true } });
  f.tables.profiles = [{ id: 'u1', club_id: L.C, role: 'player' }];
  f.tables.training_sessions = [{ id: 'ts2', club_id: L.C, starts_at: iso(30 * H), minutes: 80, venue: 'Main pitch', focus: 'Kickouts', plan: [], show_plan: true, cancelled: false }];
  f.rpc.training_me = { player: { id: 'p1', name: 'Ciaran Byrne' }, squad: [], sessions: f.tables.training_sessions, checkins: [], feedback: [] };
  return f;
}
// A stand-in push service: permission granted, a registration whose subscribe hands back a subscription.
const FAKE_PUSH = () => {
  window.__pushLog = [];
  let sub = null;
  const mkSub = () => ({ endpoint: 'https://push.example/abc', toJSON: () => ({ endpoint: 'https://push.example/abc', keys: { p256dh: 'P256', auth: 'AUTH' } }), unsubscribe: async () => { window.__pushLog.push('unsub'); sub = null; return true; } });
  const reg = { pushManager: { getSubscription: async () => sub, subscribe: async o => { window.__pushLog.push('subscribe ' + (o.applicationServerKey instanceof Uint8Array) + ' ' + o.userVisibleOnly); sub = mkSub(); return sub; } } };
  let registered = false;
  Object.defineProperty(navigator, 'serviceWorker', { value: { register: async u => { window.__pushLog.push('register ' + u); registered = true; return reg; }, getRegistration: async () => registered ? reg : undefined, ready: Promise.resolve(reg) } });
  window.PushManager = window.PushManager || function() {};
  window.Notification = { permission: 'default', requestPermission: async () => { window.Notification.permission = 'granted'; return 'granted'; } };
};
module.exports = async function(t) {
  let r = await L.open({ fixtures: fx(), init: FAKE_PUSH }), p = r.page;
  await p.route('**/functions/v1/training-reminders', rt => rt.fulfill({ status: 200, contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify({ publicKey: 'BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA' }) }));
  await p.getByText('Training', { exact: true }).first().click(); await L.wait(p, 1200);
  t.ok('reminders card offers to turn on', /Get the session plan 4 hours before training/.test(await L.text(p)) && /Turn on reminders/.test(await L.text(p)));
  await L.clickTxt(p, '^Turn on reminders$'); await L.wait(p, 800);
  t.eq('service worker registered and subscribed', await p.evaluate(() => window.__pushLog), ['register sw.js', 'subscribe true true']);
  const w = await p.evaluate(() => (window.__rsaWrites || []).filter(x => x[0] === 'push_subscriptions').map(x => x[2]));
  t.ok('subscription saved against the club', w.length === 1 && JSON.stringify(w[0]).includes('https://push.example/abc') && JSON.stringify(w[0]).includes(L.C) && JSON.stringify(w[0]).includes('P256'), JSON.stringify(w));
  t.eq('card shows reminders on', await p.getAttribute('[data-tr-reminders]', 'data-tr-reminders'), 'on');
  await L.clickTxt(p, '^Turn off$'); await L.wait(p, 600);
  t.ok('turned off: unsubscribed and back to off', (await p.evaluate(() => window.__pushLog)).includes('unsub') && (await p.getAttribute('[data-tr-reminders]', 'data-tr-reminders')) === 'off');
  t.eq('no page errors', r.errors, []);
  await r.browser.close();
  // A tapped reminder opens the app at ?go=training.
  r = await L.open({ fixtures: fx(), hash: '?go=training' }); p = r.page; await L.wait(p, 800);
  t.ok('a tapped reminder opens Training', await p.evaluate(() => !!document.querySelector('[data-training]')) && !/go=training/.test(await p.evaluate(() => location.search)));
  t.eq('deep link: no page errors', r.errors, []);
  await r.browser.close();
};

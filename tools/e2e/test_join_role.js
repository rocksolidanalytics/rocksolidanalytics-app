// Joining a club with a code: a management code makes the account an analyst straight away
// (join_club returns the role), a player code a player. Made-up club and codes.
const L = require('./lib.js');
module.exports = async function(t) {
  for (const [role, code, mgmt] of [['analyst', 'TESTMG01', true], ['player', 'TEST01', false]]) {
    const f = L.fixtures();
    f.tables.profiles = [{ id: 'u1', club_id: null, role: 'player' }];
    f.rpc.join_club = { club_id: L.C, name: 'Ballyvale Gaels', role };
    const r = await L.open({ fixtures: f }), p = r.page;
    await L.clickTxt(p, 'join my club'); await L.wait(p, 400);
    await p.locator('input[placeholder="e.g. A3F9K2"]').fill(code);
    await L.clickTxt(p, '^Join'); await L.wait(p, 1500);
    const s = await L.text(p);
    t.ok(role + ': lands on the club Home', /Ballyvale Gaels/.test(s), s.slice(0, 300));
    t.eq(role + ': management tiles ' + (mgmt ? 'shown' : 'hidden'), /New match/.test(s), mgmt);
    t.eq(role + ': no page errors', r.errors, []);
    await r.browser.close();
  }
};

// Tactical pad names: management pick a squad player for each of our jerseys (or fill them from
// preferred positions); surnames show under the jerseys and, in hurling and camogie, each
// player's helmet colour sits on top. Names are saved with a set play. Made-up squad.
const L = require('./lib.js');
module.exports = async function(t) {
  for (const sport of ['hurling', 'football']) {
    const f = L.fixtures({ club: { sport } });
    f.tables.players = [{ id: 'q1', club_id: L.C, name: 'Cian Byrne', helmet: 'red+white', preferred_slot: 1 }, { id: 'q2', club_id: L.C, name: 'Eoin Walsh', helmet: 'blue', preferred_slot: 6 },
      { id: 'q3', club_id: L.C, name: 'Aidan Farrell', helmet: null, preferred_slot: 14 }, { id: 'q4', club_id: L.C, name: 'Shane Lynch', helmet: 'green', preferred_slot: null }];
    f.tables.clubs[0].tag_settings = { plays: [] };
    const r = await L.open({ fixtures: f, w: 390, h: 844 }), p = r.page;
    await p.getByText('Tactical pad', { exact: true }).first().click(); await L.wait(p, 1200);
    await L.clickTxt(p, 'Names$'); await L.wait(p, 300);
    t.ok(sport + ': names panel with a pick for each of our 15', (await p.locator('[data-tac-names] select').count()) === 15);
    await L.clickTxt(p, '^Fill from preferred positions$'); await L.wait(p, 300);
    const on = await p.evaluate(() => [...document.querySelectorAll('[data-tac-name]')].map(g => g.getAttribute('data-tac-name') + ':' + g.textContent));
    t.ok(sport + ': filled from preferred positions with surnames', on.length === 3 && on.some(x => /^Cian Byrne:1Byrne$/.test(x)) && on.some(x => /^Aidan Farrell:14Farrell$/.test(x)), JSON.stringify(on));
    await p.selectOption('select[aria-label="Player for number 2"]', 'q4'); await L.wait(p, 200);
    t.ok(sport + ': pick a player by hand', await p.evaluate(() => !!document.querySelector('[data-tac-name="Shane Lynch"]')));
    const hel = await p.evaluate(() => [...document.querySelectorAll('[data-tac-helmet]')].map(g => g.getAttribute('data-tac-helmet')).sort());
    if (sport === 'hurling') t.eq('hurling: helmets on named players that have one', hel, ['blue', 'green', 'red+white']);
    else t.eq('football: no helmets', hel, []);
    await L.clickTxt(p, '^\\+ Step$'); await L.wait(p, 200);
    await L.clickTxt(p, '^Save$'); await L.wait(p, 200);
    await p.fill('input[placeholder^="Name, e.g."]', 'Puckout long left'); await p.keyboard.press('Enter'); await L.wait(p, 800);
    const saved = await p.evaluate(() => (window.__rsaWrites || []).filter(x => x[0] === 'clubs').map(x => x[2]).pop());
    const pl = saved && saved.tag_settings && saved.tag_settings.plays && saved.tag_settings.plays[0];
    t.ok(sport + ': names saved with the play', pl && Object.values(pl.names || {}).map(x => x.n).sort().join(',') === 'Aidan Farrell,Cian Byrne,Eoin Walsh,Shane Lynch', JSON.stringify(pl && pl.names));
    if (sport === 'hurling') await L.shot(p, 'tac_names_hurling');
    t.eq(sport + ': no page errors', r.errors, []);
    await r.browser.close();
  }
};

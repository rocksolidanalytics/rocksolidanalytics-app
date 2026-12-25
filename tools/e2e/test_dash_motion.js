// Dashboard motion: opening a match, the score and top stats count up from zero and end on the
// right numbers, the sections rise in and the momentum chart wipes in. With reduced motion asked
// for, numbers show at once and nothing animates. Made-up data.
const L = require('./lib.js');
module.exports = async function(t) {
  for (const rm of ['no-preference', 'reduce']) {
    const r = await L.open({ fixtures: L.fixtures(), w: 390, h: 844, reducedMotion: rm }), p = r.page;
    await L.openLastMatch(p);
    await p.waitForSelector('[data-fm="score"]');
    const early = await p.evaluate(() => document.querySelector('[data-fm="score"]').innerText.replace(/\s+/g, ' '));
    await L.wait(p, 1600);
    const late = await p.evaluate(() => document.querySelector('[data-fm="score"]').innerText.replace(/\s+/g, ' '));
    const anim = await p.evaluate(() => { const g = el => el ? getComputedStyle(el).animationName : null; return { panel: g(document.querySelector('[data-fm="panel"] > *')), mom: g(document.querySelector('[data-momentum] svg')) }; });
    t.ok(rm + ': final score shows both sides with totals', /\d+-\d\d \(\d+\).*\d+-\d\d \(\d+\)/.test(late), late);
    if (rm === 'no-preference') {
      t.ok('motion: score starts counting from zero', early !== late && /0-0\d|0-00/.test(early), early + ' -> ' + late);
      t.eq('motion: sections rise in and the chart wipes in', anim, { panel: 'rsaUp', mom: 'rsaWipe' });
    } else {
      t.eq('reduced motion: score shows its value at once', early, late);
      t.eq('reduced motion: nothing animates', anim, { panel: 'none', mom: 'none' });
    }
    t.eq(rm + ': no page errors', r.errors, []);
    await r.browser.close();
  }
};

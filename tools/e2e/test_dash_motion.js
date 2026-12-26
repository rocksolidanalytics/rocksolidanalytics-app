// Dashboard motion: opening a match, the score and top stats count up from zero and end on the
// right numbers, the sections rise in and the momentum chart wipes in. The same match opened
// again in the session shows at once. With reduced motion asked for, or Animations switched off,
// numbers show at once and nothing animates. Made-up data.
const L = require('./lib.js');
const score = p => p.evaluate(() => document.querySelector('[data-fm="score"]').innerText.replace(/\s+/g, ' '));
const anim = p => p.evaluate(() => { const g = el => el ? getComputedStyle(el).animationName : null; return { panel: g(document.querySelector('[data-fm="panel"] > *')), mom: g(document.querySelector('[data-momentum] svg')) }; });
module.exports = async function(t) {
  for (const rm of ['no-preference', 'reduce']) {
    const r = await L.open({ fixtures: L.fixtures(), w: 390, h: 844, reducedMotion: rm }), p = r.page;
    await L.openLastMatch(p);
    await p.waitForSelector('[data-fm="score"]');
    const early = await score(p);
    await L.wait(p, 1600);
    const late = await score(p), a = await anim(p);
    t.ok(rm + ': final score shows both sides with totals', /\d+-\d\d \(\d+\).*\d+-\d\d \(\d+\)/.test(late), late);
    if (rm === 'no-preference') {
      t.ok('motion: score starts counting from zero', early !== late && /0-0\d|0-00/.test(early), early + ' -> ' + late);
      t.eq('motion: sections rise in and the chart wipes in', a, { panel: 'rsaUp', mom: 'rsaWipe' });
      // Below the screen on a phone: top stats wait at zero, then play when scrolled to.
      const topSt = () => p.evaluate(() => { const t = document.querySelector('[data-fm="top"]'); return { below: t.getBoundingClientRect().top > innerHeight, ps: t.style.animationPlayState, n: t.querySelector('[data-fm-row] span').innerText }; });
      const held = await topSt();
      if (held.below) {
        t.eq('scroll: top stats held below the screen', [held.ps, held.n], ['paused', '0']);
        await p.evaluate(() => document.querySelector('[data-fm="top"]').scrollIntoView({ block: 'center' })); await L.wait(p, 1300);
        const shown = await topSt();
        t.ok('scroll: top stats play and count up when seen', shown.ps === 'running' && shown.n !== '0', JSON.stringify(shown));
      } else t.ok('scroll: top stats below the screen on a phone', false, JSON.stringify(held));
      // Back to the list and into the same match: shown at once this time.
      await L.clickTxt(p, 'All matches'); await L.wait(p, 500);
      await p.evaluate(() => { const b = [...document.querySelectorAll('#root button')].find(x => /Rathnew/.test(x.innerText)); if (!b) throw new Error('no match row'); b.click(); });
      await p.waitForSelector('[data-fm="score"]');
      const again = await score(p), a2 = await anim(p);
      t.eq('second visit: score shows its value at once', again, late);
      t.eq('second visit: nothing animates', a2, { panel: 'none', mom: 'none' });
      // Eleven minutes later the same match animates again.
      await p.evaluate(() => { const real = Date.now.bind(Date); Date.now = () => real() + 11 * 60000; });
      await L.clickTxt(p, 'All matches'); await L.wait(p, 500);
      await p.evaluate(() => { const b = [...document.querySelectorAll('#root button')].find(x => /Rathnew/.test(x.innerText)); b.click(); });
      await p.waitForSelector('[data-fm="score"]');
      t.eq('after 10 minutes away: animates again', (await anim(p)).panel, 'rsaUp');
    } else {
      t.eq('reduced motion: score shows its value at once', early, late);
      t.eq('reduced motion: nothing animates', a, { panel: 'none', mom: 'none' });
    }
    t.eq(rm + ': no page errors', r.errors, []);
    await r.browser.close();
  }
  // Home: cards rise in the first time, then show at once when you come back to it.
  {
    const r = await L.open({ fixtures: L.fixtures(), w: 390, h: 844 }), p = r.page;
    const homeAnim = () => p.evaluate(() => { const h = document.querySelector('.rsa-casc'); return h ? [h.getAttribute('data-anim'), getComputedStyle(h.children[1]).animationName] : null; });
    t.eq('home: first visit rises in', await homeAnim(), ['1', 'rsaUp']);
    await L.openLastMatch(p); await p.waitForSelector('[data-fm="score"]');
    await p.evaluate(() => document.querySelector('#root button').click());
    await L.wait(p, 700);
    const back = await homeAnim();
    t.eq('home: coming back shows it at once', back, ['0', 'none']);
    t.eq('home: no page errors', r.errors, []);
    await r.browser.close();
  }
  // Animations switched off on the device: the first visit is still too.
  const r = await L.open({ fixtures: L.fixtures(), w: 390, h: 844 }), p = r.page;
  t.ok('Animations switch is beside Appearance', await p.evaluate(() => !!document.querySelector('[data-motion-pick]')));
  await p.evaluate(() => { const b = [...document.querySelectorAll('[data-motion-pick] button')].find(x => x.innerText.trim() === 'OFF'); b.click(); });
  t.eq('switch saves off on this device', await p.evaluate(() => localStorage.getItem('rsa_motion')), 'off');
  await L.openLastMatch(p);
  await p.waitForSelector('[data-fm="score"]');
  const e2 = await score(p); await L.wait(p, 1200);
  t.eq('animations off: score shows its value at once', e2, await score(p));
  t.eq('animations off: nothing animates', await anim(p), { panel: 'none', mom: 'none' });
  t.eq('animations off: no page errors', r.errors, []);
  await r.browser.close();
};

// Share a match as a picture: the Share button on a match makes a 1080 x 1350 PNG and hands it to
// the phone share sheet, or saves it where there is none. Made-up data.
const L = require('./lib.js');
module.exports = async function(t) {
  // No share sheet (a computer): the picture is saved.
  let r = await L.open({ fixtures: L.fixtures(), w: 390, h: 844 }), p = r.page;
  await L.openLastMatch(p); await p.waitForSelector('[data-share-card]');
  const dl = p.waitForEvent('download'); await p.click('[data-share-card]'); const f = await dl;
  t.ok('saved as a named PNG', /^Ballyvale-Gaels-v-.+\.png$/.test(f.suggestedFilename()), f.suggestedFilename());
  const buf = require('fs').readFileSync(await f.path());
  t.eq('picture is 1080 x 1350', [buf.readUInt32BE(16), buf.readUInt32BE(20)], [1080, 1350]);
  t.eq('computer: no page errors', r.errors, []);
  await r.browser.close();
  // A phone with a share sheet: the picture goes to it as a file.
  r = await L.open({ fixtures: L.fixtures(), w: 390, h: 844, init: () => { window.__shared = null; navigator.canShare = o => !!(o && o.files); navigator.share = async o => { window.__shared = { n: o.files.length, type: o.files[0].type, size: o.files[0].size, title: o.title }; }; } }); p = r.page;
  await L.openLastMatch(p); await p.waitForSelector('[data-share-card]');
  await p.click('[data-share-card]'); await L.wait(p, 800);
  const sh = await p.evaluate(() => window.__shared);
  t.ok('phone: handed to the share sheet as one PNG', sh && sh.n === 1 && sh.type === 'image/png' && sh.size > 20000 && /^Ballyvale Gaels v /.test(sh.title), JSON.stringify(sh));
  t.eq('phone: no page errors', r.errors, []);
  await r.browser.close();
};

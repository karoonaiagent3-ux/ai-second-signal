// node render_inserts.js data.json outdir [--still t1,t2]
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
(async () => {
  const [dataF, outDir, flag, st] = process.argv.slice(2); const data = JSON.parse(fs.readFileSync(dataF, 'utf8'));
  const F = path.resolve(__dirname, '../../assets/fonts') + '/';
  const css = `@font-face{font-family:'Inter';src:url('file://${F}Inter-ExtraBold.otf');font-weight:800}@font-face{font-family:'Inter';src:url('file://${F}Inter-Bold.otf');font-weight:700}@font-face{font-family:'JetBrains Mono';src:url('file://${F}JetBrainsMono-Bold.ttf');font-weight:700 800}`;
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 2; });
  await p.addInitScript(`window.DATA=${JSON.stringify(data)};`);
  await p.goto('file://' + path.resolve(__dirname, 'style_scenes.html')); await p.addStyleTag({ content: css });
  await p.evaluate(() => Promise.all(["800 66px Inter", "700 24px 'JetBrains Mono'"].map(f => document.fonts.load(f))));
  await p.evaluate(() => new Promise(r => { const i = new Image(); i.onload = r; i.onerror = r; i.src = 'logo.png'; }));
  fs.mkdirSync(outDir, { recursive: true });
  const el = await p.$('canvas');
  const shot = async (t, f) => { await p.evaluate(t => window.seek(t), t); await el.screenshot({ path: f, omitBackground: true }); };
  if (flag === '--still') { for (const t of st.split(',')) await shot(+t, path.join(outDir, `still_${t}.png`)); }
  else for (const s of data.scenes) for (let i = Math.ceil(s.t0 * 30); i / 30 < s.t1; i++) await shot(i / 30, path.join(outDir, `f${String(i).padStart(5, '0')}.png`));
  await b.close();
})();

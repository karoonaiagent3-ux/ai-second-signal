// node render.js <workdir> <out.mp4 | --still t1,t2,...>
// Renders <workdir>/engine.html frame by frame (window.seek) with <workdir>/data.json and muxes <workdir>/vo.wav.
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path'); const { spawn } = require('child_process');
(async () => {
  const [dir, out, stills] = process.argv.slice(2); const R = f => path.resolve(dir, f);
  const data = JSON.parse(fs.readFileSync(R('data.json'), 'utf8'));
  const fonts = fs.readdirSync(R('fonts')).filter(f => /\.(otf|ttf)$/.test(f)).map(f => {
    const fam = f.startsWith('Inter') ? 'Inter' : f.startsWith('JetBrains') ? 'JetBrains Mono' : 'Liberation Serif';
    const w = /ExtraBold/.test(f) ? 800 : /SemiBold/.test(f) ? 600 : /Bold/.test(f) ? 700 : 400, st = /Italic/.test(f) ? 'italic' : 'normal';
    return `@font-face{font-family:'${fam}';src:url('file://${R('fonts/' + f)}');font-weight:${w};font-style:${st}}`; }).join('\n');
  let exe; for (const p of [process.env.CHROME_PATH, '/opt/pw-browsers/chromium']) if (p && fs.existsSync(p) && fs.statSync(p).isFile()) exe = p;
  const b = await chromium.launch(exe ? { executablePath: exe } : {});
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 2; });
  await p.addInitScript(`window.DATA=${JSON.stringify(data)};window.RENDER=true;`);
  await p.goto('file://' + R('engine.html')); await p.addStyleTag({ content: fonts });
  await p.evaluate(() => Promise.all([...document.fonts].map(f => f.load().catch(() => 0))));
  await p.evaluate(() => document.fonts.ready);
  await p.evaluate(() => Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))));
  await p.evaluate(() => window.layoutHook());
  if (out === '--still') { for (const t of stills.split(',')) { await p.evaluate(t => window.seek(t), +t); await p.screenshot({ path: R(`st_${t}.png`) }); } await b.close(); return; }
  const fps = data.timing.fps, n = Math.ceil(data.timing.dur * fps);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-', '-i', R('vo.wav'),
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(fps), '-g', '60', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2',
    '-shortest', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let i = 0; i < n; i++) { await p.evaluate(t => window.seek(t), i / fps); const buf = await p.screenshot({ type: 'jpeg', quality: 93 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); if (i % 300 == 0) console.error('frame', i, '/', n); }
  ff.stdin.end(); const code = await new Promise(r => ff.on('close', r)); await b.close(); if (code) process.exit(1);
})();

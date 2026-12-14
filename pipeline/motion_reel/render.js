// node render.js reel.html out.mp4|--still t1,t2,... ; frame-exact via window.seek
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path'); const { spawn } = require('child_process');
(async () => {
  const [html, out, stills] = [process.argv[2], process.argv[3], process.argv[4]];
  const data = JSON.parse(fs.readFileSync('data.json', 'utf8'));
  const fonts = fs.readdirSync('fonts').map(f => {
    const fam = f.startsWith('Inter') ? 'Inter' : f.startsWith('JetBrains') ? 'JetBrains Mono' : 'Liberation Serif';
    const w = /ExtraBold/.test(f) ? 800 : /SemiBold/.test(f) ? 600 : /Bold/.test(f) ? 700 : 400;
    const st = /Italic/.test(f) ? 'italic' : 'normal';
    return `@font-face{font-family:'${fam}';src:url('file://${path.resolve('fonts', f)}');font-weight:${w};font-style:${st}}`; }).join('\n');
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await p.addInitScript(`window.DATA=${JSON.stringify(data)};window.RENDER=true;`);
  await p.goto('file://' + path.resolve(html)); await p.addStyleTag({ content: fonts });
  await p.evaluate(() => document.fonts.ready); await p.evaluate(() => Promise.all([...document.fonts].map(f => f.load().catch(() => 0))));
  await p.evaluate(() => { layoutHook(); });
  if (out === '--still') {
    for (const t of stills.split(',')) { await p.evaluate(t => window.seek(t), +t); await p.screenshot({ path: `st_${t}.png` }); }
    await b.close(); return; }
  const dur = data.timing.dur, fps = data.timing.fps, n = Math.ceil(dur * fps);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-', '-i', 'vo.wav',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(fps), '-g', '60', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', '-shortest', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let i = 0; i < n; i++) { await p.evaluate(t => window.seek(t), i / fps); const buf = await p.screenshot({ type: 'jpeg', quality: 93 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); if (i % 150 == 0) console.error('frame', i, '/', n); }
  ff.stdin.end(); await new Promise(r => ff.on('close', r)); await b.close();
})();

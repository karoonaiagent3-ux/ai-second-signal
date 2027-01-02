// node shoot.js all|name1,name2 [samples=20] [outdir=assets/stills]   needs: npm i -g playwright, npm i three (in THREE_DIR, default cwd)
const { chromium } = require('playwright'), fs = require('fs'), http = require('http'), path = require('path');
(async () => {
  const [names = 'all', samples = '20', out = path.join(__dirname, '../../assets/stills')] = process.argv.slice(2), mods = process.env.THREE_DIR || process.cwd();
  const srv = http.createServer((q, s) => { const f = q.url.startsWith('/node_modules/') ? path.join(mods, path.normalize(q.url)) : path.join(__dirname, 'scene.html');
    s.setHeader('content-type', f.endsWith('.js') ? 'text/javascript' : 'text/html'); fs.createReadStream(f).on('error', () => { s.statusCode = 404; s.end(); }).pipe(s); }).listen(0, '127.0.0.1');
  await new Promise(r => srv.on('listening', r));
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage();
  p.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 2; });
  await p.goto(`http://127.0.0.1:${srv.address().port}/`); await p.waitForFunction('window.ok', null, { timeout: 20000 });
  for (const n of names === 'all' ? await p.evaluate('names') : names.split(',')) try {
    const d = await p.evaluate(([n, k]) => shoot(n, k), [n, +samples]); fs.writeFileSync(path.join(out, n + '.jpg'), Buffer.from(d.split(',')[1], 'base64')); console.log(n);
  } catch (e) { console.error(n, e.message.slice(0, 200)); process.exitCode = 2; }
  await b.close(); srv.close();
})();

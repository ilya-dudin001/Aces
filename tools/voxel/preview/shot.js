// node shot.js <страница?параметры> <out.png> [w] [h]
// Файлы отдаются прямо из каталога preview через перехват запросов Playwright —
// отдельный HTTP-сервер не нужен.
const {chromium} = require('playwright');
const fs = require('fs');
const path = require('path');

const ROOT = __dirname;
const TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json',
  '.glb': 'model/gltf-binary', '.png': 'image/png'};

(async () => {
  const [page, out, w = 1600, h = 900] = process.argv.slice(2);
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const ctx = await b.newContext({viewport: {width: +w, height: +h}});
  await ctx.route('http://preview.local/**', async route => {
    const rel = decodeURIComponent(new URL(route.request().url()).pathname).replace(/^\/+/, '');
    const file = path.join(ROOT, rel);
    if (!file.startsWith(ROOT) || !fs.existsSync(file)) return route.fulfill({status: 404, body: 'not found'});
    route.fulfill({status: 200, body: fs.readFileSync(file),
      headers: {'content-type': TYPES[path.extname(file)] || 'application/octet-stream'}});
  });
  const p = await ctx.newPage();
  p.on('console', m => { if (!m.text().includes('GPU stall')) console.log('[page]', m.text()); });
  p.on('pageerror', e => console.log('[error]', e.message));
  await p.goto('http://preview.local/' + page);
  await p.waitForFunction(() => window.done === true, null, {timeout: 300000});
  await (await p.$('canvas')).screenshot({path: out});
  await b.close();
})();

// node shot.js <url-path> <out.png> [w] [h]
const {chromium} = require('playwright');
(async () => {
  const [path, out, w = 1600, h = 900] = process.argv.slice(2);
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: +w, height: +h}});
  p.on('console', m => console.log('[page]', m.text()));
  p.on('pageerror', e => console.log('[error]', e.message));
  await p.goto((process.env.PREVIEW_URL || 'http://127.0.0.1:8765/') + path);
  await p.waitForFunction(() => window.done === true, null, {timeout: 240000});
  await (await p.$('canvas')).screenshot({path: out});
  await b.close();
})();

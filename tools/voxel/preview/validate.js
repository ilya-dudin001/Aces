const v = require('gltf-validator'); const fs = require('fs');
(async () => { for (const f of process.argv.slice(2)) {
  const r = await v.validateBytes(new Uint8Array(fs.readFileSync(f)));
  const i = r.issues; console.log(f.split('/').slice(-2).join('/'), 'errors', i.numErrors, 'warnings', i.numWarnings,
    i.messages.filter(m => m.severity <= 1).slice(0, 3).map(m => m.code + ': ' + m.message).join(' | '));
}})();

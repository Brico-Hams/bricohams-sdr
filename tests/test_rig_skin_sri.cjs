const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const src = fs.readFileSync(path.join(__dirname,
    '../files/htdocs/plugins/receiver/rig_skin/rig_skin.js'), 'utf8');
assert.match(src, /satellite\.js@5\.0\.0\/dist\/satellite\.min\.js/);
const sri = src.match(/\.integrity = '(sha384-[A-Za-z0-9+/]{64})'/);
assert.ok(sri, 'satellite.js script must set a sha384 integrity');
assert.match(src, /\.crossOrigin = 'anonymous'/);
assert.match(src, /dxsummit[^\n]*\)\s*\.done\([\s\S]*?\.fail\(/, 'dxsummit getJSON needs .fail');
console.log('rig_skin SRI/CORS attributes: PASS');

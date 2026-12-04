// Flattens a loading screen's layers (00 at the back) into one canvas. Each layer's file name ends
// in _d<x>x<y>, its offset on the 3840x2160 screen.
// Run directly: node loading.js <images dir> <prefix> <out.png> [scale]
const fs = require('fs'), path = require('path');
const { createCanvas } = require('@napi-rs/canvas');
const { ddsCanvas } = require('./dds');

function flatten(dir, prefix, scale = 1) {
  const files = fs.readdirSync(dir).filter(f => f.startsWith(prefix + '_') && f.endsWith('.dds')).sort();
  if (!files.length) throw new Error(`no layers named ${prefix}_* in ${dir}`);
  const c = createCanvas(Math.round(3840 * scale), Math.round(2160 * scale));
  const g = c.getContext('2d');
  for (const f of files) {
    const m = f.match(/_d(\d+)x(\d+)\.dds$/);
    const layer = ddsCanvas(path.join(dir, f));
    g.drawImage(layer, Number(m[1]) * scale, Number(m[2]) * scale, layer.width * scale, layer.height * scale);
  }
  return c;
}

if (require.main === module) {
  const [dir, prefix, out, scale = '1'] = process.argv.slice(2);
  fs.writeFileSync(out, flatten(dir, prefix, Number(scale)).toBuffer('image/png'));
  console.log(out);
}
module.exports = { flatten };

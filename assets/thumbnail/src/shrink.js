// Re-encodes PNGs with libimagequant (lossy palette PNG) so each is under Steam's 1 MB preview limit.
// Usage: node shrink.js [src dir] [dst dir], by default local/thumbnail/out and local/thumbnail/final.
const fs = require('fs'), path = require('path');
const { pngQuantize } = require('@napi-rs/image');
const WORK = path.resolve(__dirname, '../../../local/thumbnail');
const [src = path.join(WORK, 'out'), dst = path.join(WORK, 'final')] = process.argv.slice(2);
fs.mkdirSync(dst, { recursive: true });
(async () => {
  for (const f of fs.readdirSync(src).filter(f => f.endsWith('.png')).sort()) {
    const input = fs.readFileSync(path.join(src, f));
    const out = await pngQuantize(input, { minQuality: 80, maxQuality: 98, speed: 1 });
    fs.writeFileSync(path.join(dst, f), out);
    console.log(f.padEnd(26), Math.round(input.length / 1024) + ' KB ->', Math.round(out.length / 1024) + ' KB');
  }
})();

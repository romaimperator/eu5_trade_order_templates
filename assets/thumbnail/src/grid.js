// Decodes DDS files and tiles them into one PNG: grid.js out cols cellW cellH files...
const fs = require('fs'), path = require('path');
const { createCanvas } = require('@napi-rs/canvas');
const { ddsCanvas } = require('./dds');
const [out, cols, cw, ch, ...files] = process.argv.slice(2);
const n = files.length, C = Number(cols), W = Number(cw), H = Number(ch);
const c = createCanvas(C * W, Math.ceil(n / C) * (H + 18));
const g = c.getContext('2d');
g.fillStyle = '#333'; g.fillRect(0, 0, c.width, c.height);
files.forEach((f, i) => {
  const x = (i % C) * W, y = Math.floor(i / C) * (H + 18);
  try {
    const img = ddsCanvas(f);
    const k = Math.min((W - 4) / img.width, (H - 4) / img.height);
    g.drawImage(img, x + 2, y + 2, img.width * k, img.height * k);
  } catch (e) { g.fillStyle = '#f66'; g.fillText(String(e).slice(0, 40), x + 4, y + 20); }
  g.fillStyle = '#eee'; g.font = '12px sans-serif';
  g.fillText(path.basename(f, '.dds').slice(0, 44), x + 4, y + H + 13);
});
fs.writeFileSync(out, c.toBuffer('image/png'));

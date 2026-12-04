// Decodes a DDS file to a canvas (level 0, or the first level no wider than maxWidth).
const fs = require('fs');
const { parseDDSHeader, findLayer, decodeImage } = require('dds-ktx-parser');
const { createCanvas } = require('@napi-rs/canvas');

function ddsCanvas(file, level = 0) {
  const bytes = new Uint8Array(fs.readFileSync(file));
  const info = parseDDSHeader(bytes);
  if (!info) throw new Error('unreadable DDS: ' + file);
  const layer = findLayer(info, level);
  const rgba = decodeImage(bytes, info.format, layer);
  const { width, height } = layer.shape;
  const c = createCanvas(width, height);
  const g = c.getContext('2d');
  const img = g.createImageData(width, height);
  img.data.set(rgba);
  g.putImageData(img, 0, 0);
  return c;
}
module.exports = { ddsCanvas };

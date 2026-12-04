// Shared drawing helpers for the thumbnail versions.
const fs = require('fs');
const path = require('path');
const { createCanvas, loadImage, GlobalFonts } = require('@napi-rs/canvas');
const { ddsCanvas } = require('./dds');
const { flatten } = require('./loading');

// The game's files (EU5_GAME_DIR overrides), and the git-ignored folder for generated images.
const GAME = (process.env.EU5_GAME_DIR || '/mnt/eu5_gamefiles/game').replace(/\/?$/, '/');
const WORK = path.resolve(__dirname, '../../../local/thumbnail');
const UI = GAME + 'main_menu/gfx/interface/';
const FONTS = GAME + 'loading_screen/fonts/';
GlobalFonts.registerFromPath(FONTS + 'CormorantGaramond/CormorantGaramond-Bold.ttf', 'Cormorant Bold');
GlobalFonts.registerFromPath(FONTS + 'CormorantGaramond/CormorantGaramond-SemiBold.ttf', 'Cormorant SemiBold');
GlobalFonts.registerFromPath(FONTS + 'CormorantGaramond/CormorantGaramond-SemiBoldItalic.ttf', 'Cormorant SemiBold Italic');
GlobalFonts.registerFromPath(FONTS + 'NotoSerifDisplay/NotoSerifDisplay-Black.ttf', 'NSD Black');
GlobalFonts.registerFromPath(FONTS + 'NotoSerifDisplay/NotoSerifDisplay-ExtraBold.ttf', 'NSD ExtraBold');
GlobalFonts.registerFromPath(FONTS + 'NotoSerifDisplay/NotoSerifDisplay-Bold.ttf', 'NSD Bold');
GlobalFonts.registerFromPath(FONTS + 'NotoSerifDisplay/NotoSerifDisplay-SemiBold.ttf', 'NSD SemiBold');
GlobalFonts.registerFromPath(FONTS + 'NotoSerifDisplay/NotoSerifDisplay_Condensed-Black.ttf', 'NSD Cond Black');
GlobalFonts.registerFromPath(FONTS + 'NotoSerifDisplay/NotoSerifDisplay_Condensed-ExtraBold.ttf', 'NSD Cond ExtraBold');
GlobalFonts.registerFromPath(FONTS + 'NotoSans/NotoSans-SemiBold.ttf', 'Noto Sans SemiBold');
GlobalFonts.registerFromPath(FONTS + 'NotoSans/NotoSans-Regular.ttf', 'Noto Sans');

const S = 1024;

function canvas(w = S, h = S) { const c = createCanvas(w, h); return [c, c.getContext('2d')]; }
function dds(rel) { return ddsCanvas(rel.startsWith('/') ? rel : UI + rel); }
function goods(name) { return dds(`icons/trade_goods/icon_goods_${name}.dds`); }
async function png(file) { return loadImage(fs.readFileSync(file)); }

// A path in the work folder, with its folder created.
function work(rel) {
  const p = path.join(WORK, rel);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  return p;
}

// A loading screen flattened to one 3840x2160 image, cached in the work folder.
async function loadingScreen(name) {
  const cached = work(`art/ls_${name}.png`);
  if (!fs.existsSync(cached)) {
    const dir = GAME + 'loading_screen/gfx/loading_screen_assets/00/images';
    fs.writeFileSync(cached, flatten(dir, `loading_screen_${name}`).toBuffer('image/png'));
  }
  return png(cached);
}

// Draws src cropped to (sx, sy, sw, sh) into (dx, dy, dw, dh).
function crop(g, src, sx, sy, sw, sh, dx, dy, dw, dh) { g.drawImage(src, sx, sy, sw, sh, dx, dy, dw, dh); }

// Rectangle with concave quarter-circle notches at the corners.
function notchedPath(g, x, y, w, h, r) {
  g.moveTo(x + r, y);
  g.lineTo(x + w - r, y); g.arc(x + w, y, r, Math.PI, Math.PI / 2, true);
  g.lineTo(x + w, y + h - r); g.arc(x + w, y + h, r, -Math.PI / 2, Math.PI, true);
  g.lineTo(x + r, y + h); g.arc(x, y + h, r, 0, -Math.PI / 2, true);
  g.lineTo(x, y + r); g.arc(x, y, r, Math.PI / 2, 0, true);
  g.closePath();
}

function goldGradient(g, x0, y0, x1, y1) {
  const gr = g.createLinearGradient(x0, y0, x1, y1);
  gr.addColorStop(0, '#fbe7a6'); gr.addColorStop(0.22, '#d9a944'); gr.addColorStop(0.45, '#8f6420');
  gr.addColorStop(0.62, '#e8c467'); gr.addColorStop(0.8, '#a8772a'); gr.addColorStop(1, '#f3d98c');
  return gr;
}

// Outline of a frame inset d from the edges of the box (x, y, w, h), with concave notches centred
// on the box's corners of radius r + d, so outlines at different d run parallel. Adds to the path.
function framePath(g, d, r, x = 0, y = 0, w = S, h = S) {
  const R = r + d, k = Math.sqrt(R * R - d * d);
  const corners = [[x + w, y, -1, 1], [x + w, y + h, -1, -1], [x, y + h, 1, -1], [x, y, 1, 1]];
  g.moveTo(x + k, y + d);
  for (const [cx, cy, sx, sy] of corners) {
    // Entry and exit points of the notch around this corner, going clockwise.
    const horizontalFirst = (sx === -1 && sy === 1) || (sx === 1 && sy === -1);
    const p1 = horizontalFirst ? [cx + sx * k, cy + sy * d] : [cx + sx * d, cy + sy * k];
    const p2 = horizontalFirst ? [cx + sx * d, cy + sy * k] : [cx + sx * k, cy + sy * d];
    g.lineTo(p1[0], p1[1]);
    g.arc(cx, cy, R, Math.atan2(p1[1] - cy, p1[0] - cx), Math.atan2(p2[1] - cy, p2[0] - cx), true);
  }
  g.closePath();
}

// A gilded frame: a gold band from inset a to inset b with notched corners, dark outside it.
function goldFrame(g, opts = {}) {
  const { a = 8, b = 54, r = 58, outer = '#161d29', box = [0, 0, S, S] } = opts;
  const [x, y, w, h] = box;
  g.save();
  g.fillStyle = outer;
  g.beginPath(); g.rect(x, y, w, h); framePath(g, a, r, ...box); g.fill('evenodd');
  g.shadowColor = 'rgba(0,0,0,0.7)'; g.shadowBlur = 18;
  g.fillStyle = goldGradient(g, x, y, x + w, y + h);
  g.beginPath(); framePath(g, a, r, ...box); framePath(g, b, r, ...box); g.fill('evenodd');
  g.shadowColor = 'transparent';
  const bw = b - a;
  const lines = [[a + 1, '#2e1d06', 2.5], [a + 4, '#fff1c2', 1.6], [a + bw * 0.42, '#4d320b', 3], [a + bw * 0.42 + 3, '#f9e19a', 1.4],
                 [a + bw * 0.62, '#4d320b', 1.5], [b - 5, '#fff1c2', 1.6], [b - 1, '#1d1204', 3]];
  for (const [d, col, lw] of lines) {
    g.strokeStyle = col; g.lineWidth = lw;
    g.beginPath(); framePath(g, d, r, ...box); g.stroke();
  }
  g.restore();
}

// Gold lettering: gradient fill, dark outline and a drop shadow, centred on cx.
function goldText(g, text, cx, y, size, font, opts = {}) {
  const { stroke = '#22160a', strokeW = size * 0.07, shadow = 'rgba(0,0,0,0.75)', spacing = 0, fill } = opts;
  g.save();
  g.font = `${size}px "${font}"`;
  g.textAlign = 'center'; g.textBaseline = 'alphabetic';
  if (spacing) g.letterSpacing = `${spacing}px`;
  const top = y - size * 0.75, bot = y + size * 0.05;
  const gr = g.createLinearGradient(0, top, 0, bot);
  gr.addColorStop(0, '#fff6d0'); gr.addColorStop(0.35, '#f1cd6b'); gr.addColorStop(0.55, '#c8932f');
  gr.addColorStop(0.7, '#f3d27a'); gr.addColorStop(1, '#9b6a1d');
  g.shadowColor = shadow; g.shadowBlur = size * 0.12; g.shadowOffsetY = size * 0.05;
  g.lineJoin = 'round'; g.strokeStyle = stroke; g.lineWidth = strokeW;
  g.strokeText(text, cx, y);
  g.shadowColor = 'transparent';
  g.fillStyle = fill || gr;
  g.fillText(text, cx, y);
  g.restore();
}

function fitSize(g, text, font, maxW, size, spacing = 0) {
  g.save();
  for (;;) {
    g.font = `${size}px "${font}"`;
    g.letterSpacing = `${spacing}px`;
    if (g.measureText(text).width <= maxW || size < 10) { g.restore(); return size; }
    size -= 2;
  }
}

function vignette(g, strength = 0.55) {
  const gr = g.createRadialGradient(S / 2, S / 2, S * 0.3, S / 2, S / 2, S * 0.75);
  gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, `rgba(0,0,0,${strength})`);
  g.fillStyle = gr; g.fillRect(0, 0, S, S);
}

function save(c, file) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const buf = c.toBuffer('image/png');
  fs.writeFileSync(file, buf);
  console.log(file, Math.round(buf.length / 1024) + ' KB');
}

module.exports = { S, canvas, dds, goods, png, work, loadingScreen, crop, notchedPath, framePath, goldGradient, goldFrame, goldText, fitSize, vignette, save, UI, GAME, WORK };

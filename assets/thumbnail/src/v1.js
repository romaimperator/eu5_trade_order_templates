// Version 1: the Hansa harbour market in a gilded frame with a title plate, like Construction Manager.
const L = require('./lib');
(async () => {
  const [c, g] = L.canvas();
  const art = await L.loadingScreen('hansa');
  L.crop(g, art, 860, 0, 2160, 2160, 0, 0, L.S, L.S);
  L.vignette(g, 0.35);
  // Title plate.
  const px = 118, py = 84, pw = L.S - 2 * px, ph = 250;
  g.save();
  g.shadowColor = 'rgba(0,0,0,0.6)'; g.shadowBlur = 24; g.shadowOffsetY = 8;
  const bg = g.createLinearGradient(0, py, 0, py + ph);
  bg.addColorStop(0, '#2a3446'); bg.addColorStop(1, '#141b27');
  g.fillStyle = bg; g.beginPath(); L.notchedPath(g, px, py, pw, ph, 22); g.fill();
  g.restore();
  g.lineWidth = 5; g.strokeStyle = L.goldGradient(g, px, py, px + pw, py + ph); g.beginPath(); L.notchedPath(g, px, py, pw, ph, 22); g.stroke();
  g.lineWidth = 1.5; g.strokeStyle = '#c99a45'; g.beginPath(); L.notchedPath(g, px + 10, py + 10, pw - 20, ph - 20, 16); g.stroke();
  const s1 = L.fitSize(g, 'TRADE ORDER', 'Cormorant Bold', pw - 90, 120, 4);
  L.goldText(g, 'TRADE ORDER', L.S / 2, py + 118, s1, 'Cormorant Bold', { spacing: 4 });
  L.goldText(g, 'TEMPLATES', L.S / 2, py + 218, s1, 'Cormorant Bold', { spacing: 4 });
  L.goldFrame(g);
  L.save(c, L.work('out/v1_hansa_frame.png'));
})();

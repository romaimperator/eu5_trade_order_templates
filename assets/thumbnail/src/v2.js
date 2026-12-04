// Version 2: Zheng He's harbour with a blue and gold ribbon title, like the game's banner buttons.
const L = require('./lib');

// A ribbon across the canvas between y and y + h, with forked tails at both ends.
function ribbon(g, y, h, inset, notch) {
  const x0 = inset, x1 = L.S - inset;
  const path = () => {
    g.beginPath();
    g.moveTo(x0, y); g.lineTo(x1, y); g.lineTo(x1 - notch, y + h / 2); g.lineTo(x1, y + h);
    g.lineTo(x0, y + h); g.lineTo(x0 + notch, y + h / 2); g.closePath();
  };
  g.save();
  g.shadowColor = 'rgba(0,0,0,0.6)'; g.shadowBlur = 30; g.shadowOffsetY = 10;
  const bg = g.createLinearGradient(0, y, 0, y + h);
  bg.addColorStop(0, '#2f78a6'); bg.addColorStop(0.45, '#1a4f78'); bg.addColorStop(1, '#0d2d48');
  g.fillStyle = bg; path(); g.fill();
  g.restore();
  // A sheen across the ribbon, then gold bands along its top and bottom edges.
  const sh = g.createLinearGradient(x0, 0, x1, 0);
  sh.addColorStop(0, 'rgba(255,255,255,0)'); sh.addColorStop(0.3, 'rgba(255,255,255,0.10)'); sh.addColorStop(0.6, 'rgba(0,0,0,0.15)'); sh.addColorStop(1, 'rgba(255,255,255,0.05)');
  g.fillStyle = sh; path(); g.fill();
  for (const yy of [y + 7, y + h - 7]) {
    g.fillStyle = L.goldGradient(g, x0, yy - 6, x1, yy + 6);
    g.fillRect(x0 + (yy < y + h / 2 ? 0 : 0), yy - 5, x1 - x0, 10);
  }
  g.lineWidth = 2; g.strokeStyle = '#0a1a2a'; path(); g.stroke();
}

(async () => {
  const [c, g] = L.canvas();
  const art = await L.loadingScreen('zheng_he');
  L.crop(g, art, 760, 0, 2160, 2160, 0, 0, L.S, L.S);
  // Darken the lower part so the ribbon stands out.
  const fade = g.createLinearGradient(0, L.S * 0.55, 0, L.S);
  fade.addColorStop(0, 'rgba(8,14,24,0)'); fade.addColorStop(1, 'rgba(8,14,24,0.65)');
  g.fillStyle = fade; g.fillRect(0, 0, L.S, L.S);
  L.vignette(g, 0.3);
  const ry = 772, rh = 200;
  ribbon(g, ry, rh, 26, 46);
  const s1 = L.fitSize(g, 'TRADE ORDER', 'NSD Cond Black', 760, 96, 3);
  L.goldText(g, 'TRADE ORDER', L.S / 2, ry + 93, s1, 'NSD Cond Black', { spacing: 3, fill: '#f6ecd2', stroke: '#0b1e30' });
  L.goldText(g, 'TEMPLATES', L.S / 2, ry + 178, s1, 'NSD Cond Black', { spacing: 3 });
  // A thin gold rule inside a dark edge.
  g.lineWidth = 16; g.strokeStyle = '#121a26'; g.strokeRect(8, 8, L.S - 16, L.S - 16);
  g.lineWidth = 4; g.strokeStyle = L.goldGradient(g, 0, 0, L.S, L.S); g.strokeRect(18, 18, L.S - 36, L.S - 36);
  L.save(c, L.work('out/v2_fleet_ribbon.png'));
})();

// Version 3: the Workshop's classic style, a dark blue panel with a gold frame, a large serif title
// and a row of goods icons.
const L = require('./lib');

function divider(g, y, half) {
  const cx = L.S / 2;
  g.save();
  g.strokeStyle = L.goldGradient(g, cx - half, y, cx + half, y); g.lineWidth = 3;
  g.beginPath(); g.moveTo(cx - half, y); g.lineTo(cx - 26, y); g.moveTo(cx + 26, y); g.lineTo(cx + half, y); g.stroke();
  g.fillStyle = L.goldGradient(g, cx - 18, y - 18, cx + 18, y + 18);
  g.beginPath(); g.moveTo(cx, y - 16); g.lineTo(cx + 16, y); g.lineTo(cx, y + 16); g.lineTo(cx - 16, y); g.closePath(); g.fill();
  g.strokeStyle = '#2a1a05'; g.lineWidth = 1.5; g.stroke();
  for (const sx of [-1, 1]) {
    g.beginPath(); g.arc(cx + sx * (half + 8), y, 5, 0, 2 * Math.PI); g.fill();
  }
  g.restore();
}

function medallion(g, icon, cx, cy, r) {
  g.save();
  g.shadowColor = 'rgba(0,0,0,0.6)'; g.shadowBlur = 14; g.shadowOffsetY = 5;
  const bg = g.createRadialGradient(cx, cy - r * 0.3, r * 0.1, cx, cy, r);
  bg.addColorStop(0, '#34485f'); bg.addColorStop(1, '#121b28');
  g.fillStyle = bg; g.beginPath(); g.arc(cx, cy, r, 0, 2 * Math.PI); g.fill();
  g.shadowColor = 'transparent';
  g.lineWidth = 5; g.strokeStyle = L.goldGradient(g, cx - r, cy - r, cx + r, cy + r); g.stroke();
  g.lineWidth = 1.5; g.strokeStyle = '#2a1a05'; g.beginPath(); g.arc(cx, cy, r - 5, 0, 2 * Math.PI); g.stroke();
  const k = (r * 1.45) / Math.max(icon.width, icon.height);
  g.drawImage(icon, cx - icon.width * k / 2, cy - icon.height * k / 2, icon.width * k, icon.height * k);
  g.restore();
}

(async () => {
  const [c, g] = L.canvas();
  const bg = g.createRadialGradient(L.S / 2, L.S * 0.42, 40, L.S / 2, L.S / 2, L.S * 0.75);
  bg.addColorStop(0, '#243a54'); bg.addColorStop(0.6, '#14223a'); bg.addColorStop(1, '#090f1a');
  g.fillStyle = bg; g.fillRect(0, 0, L.S, L.S);
  // The game's window texture adds a worn, painted surface.
  g.save(); g.globalAlpha = 0.22; g.globalCompositeOperation = 'overlay';
  g.drawImage(L.dds('backgrounds/window_bg_texture.dds'), 0, 0, L.S, L.S); g.restore();
  L.goldFrame(g, { a: 18, b: 40, r: 44, outer: '#090f1a' });

  const s1 = L.fitSize(g, 'TRADE ORDER', 'Cormorant Bold', 800, 150, 6);
  L.goldText(g, 'TRADE ORDER', L.S / 2, 290, s1, 'Cormorant Bold', { spacing: 6 });
  const s2 = L.fitSize(g, 'TEMPLATES', 'Cormorant Bold', 820, 190, 6);
  L.goldText(g, 'TEMPLATES', L.S / 2, 450, s2, 'Cormorant Bold', { spacing: 6 });
  divider(g, 525, 300);
  const icons = ['wheat', 'cloth', 'wine', 'pepper', 'iron'];
  icons.forEach((n, i) => medallion(g, L.goods(n), L.S / 2 + (i - 2) * 160, 660, 66));
  g.save();
  g.font = '54px "Cormorant SemiBold Italic"'; g.textAlign = 'center'; g.fillStyle = '#efe2c0';
  g.shadowColor = 'rgba(0,0,0,0.8)'; g.shadowBlur = 8; g.shadowOffsetY = 3;
  g.fillText('Save your trade orders,', L.S / 2, 840);
  g.fillText('load them in any game', L.S / 2, 902);
  g.restore();
  L.save(c, L.work('out/v3_classic_panel.png'));
})();

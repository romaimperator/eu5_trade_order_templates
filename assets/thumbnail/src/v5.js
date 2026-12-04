// Version 5: the counting house (ledger, scales, coins) as a band between the title and a row of
// goods, on a dark ground without a frame.
const L = require('./lib');

function rule(g, y) {
  g.fillStyle = L.goldGradient(g, 0, y - 6, L.S, y + 6); g.fillRect(0, y - 4, L.S, 8);
  g.fillStyle = '#1d1204'; g.fillRect(0, y - 5, L.S, 1.5); g.fillRect(0, y + 4, L.S, 1.5);
}

(async () => {
  const [c, g] = L.canvas();
  const bg = g.createLinearGradient(0, 0, 0, L.S);
  bg.addColorStop(0, '#1a2638'); bg.addColorStop(1, '#0b111c');
  g.fillStyle = bg; g.fillRect(0, 0, L.S, L.S);
  g.save(); g.globalAlpha = 0.25; g.globalCompositeOperation = 'overlay';
  g.drawImage(L.dds('backgrounds/window_bg_texture.dds'), 0, 0, L.S, L.S); g.restore();

  L.goldText(g, 'TRADE ORDER', L.S / 2, 150, L.fitSize(g, 'TRADE ORDER', 'NSD Black', 880, 120, 2), 'NSD Black',
             { spacing: 2, fill: '#f4ead0' });
  L.goldText(g, 'TEMPLATES', L.S / 2, 285, L.fitSize(g, 'TEMPLATES', 'NSD Black', 880, 150, 6), 'NSD Black', { spacing: 6 });

  // The band: the counting house illustration, slightly cropped at the sides to fill the width.
  const art = L.dds('illustrations/institutions/banking.dds');
  const by = 330, bh = 430, k = bh / art.height, sw = L.S / k;
  L.crop(g, art, (art.width - sw) / 2, 0, sw, art.height, 0, by, L.S, bh);
  const shade = g.createLinearGradient(0, by, 0, by + bh);
  shade.addColorStop(0, 'rgba(0,0,0,0.25)'); shade.addColorStop(0.25, 'rgba(0,0,0,0)'); shade.addColorStop(0.8, 'rgba(0,0,0,0)'); shade.addColorStop(1, 'rgba(0,0,0,0.35)');
  g.fillStyle = shade; g.fillRect(0, by, L.S, bh);
  rule(g, by); rule(g, by + bh);

  // Goods along the bottom, as entries of an order.
  const icons = ['wheat', 'fish', 'cloth', 'wine', 'salt', 'pepper', 'iron'];
  const size = 104, gap = (L.S - 80 - icons.length * size) / (icons.length - 1);
  icons.forEach((n, i) => {
    const ic = L.goods(n), kk = size / Math.max(ic.width, ic.height);
    g.save(); g.shadowColor = 'rgba(0,0,0,0.7)'; g.shadowBlur = 10; g.shadowOffsetY = 4;
    g.drawImage(ic, 40 + i * (size + gap) + (size - ic.width * kk) / 2, 800, ic.width * kk, ic.height * kk);
    g.restore();
  });
  g.save();
  g.font = '50px "Cormorant SemiBold Italic"'; g.textAlign = 'center'; g.fillStyle = '#efe2c0';
  g.shadowColor = 'rgba(0,0,0,0.8)'; g.shadowBlur = 8; g.shadowOffsetY = 3;
  g.fillText('Save once, load in any game', L.S / 2, 975);
  g.restore();
  L.save(c, L.work('out/v5_counting_house.png'));
})();

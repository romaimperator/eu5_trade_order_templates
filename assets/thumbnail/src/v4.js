// Version 4: the templates list itself, large enough to read, over the dimmed market square.
// With --dev, the list is shorter and a red DEV BUILD line sits under it, for the dev Workshop item.
const DEV = process.argv.includes('--dev');
const L = require('./lib');

function button(g, label, x, y, w, h) {
  g.save();
  const bg = g.createLinearGradient(0, y, 0, y + h);
  bg.addColorStop(0, '#2c4a6e'); bg.addColorStop(1, '#152741');
  g.fillStyle = bg; g.beginPath(); g.roundRect(x, y, w, h, 5); g.fill();
  g.lineWidth = 2; g.strokeStyle = '#7f96b5'; g.stroke();
  g.lineWidth = 1; g.strokeStyle = 'rgba(255,255,255,0.25)'; g.beginPath(); g.roundRect(x + 3, y + 3, w - 6, h - 6, 3); g.stroke();
  g.font = '30px "NSD SemiBold"'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#efe6cc';
  g.fillText(label, x + w / 2, y + h / 2 + 1);
  g.restore();
}

(async () => {
  const [c, g] = L.canvas();
  const art = L.dds('illustrations/trade_market/trade.dds');
  g.save(); g.filter = 'blur(5px)';
  const k = L.S / art.height;
  g.drawImage(art, (L.S - art.width * k) / 2 - 60, 0, art.width * k, L.S);
  g.restore();
  g.fillStyle = 'rgba(10,12,18,0.45)'; g.fillRect(0, 0, L.S, L.S);
  L.vignette(g, 0.6);

  const s1 = L.fitSize(g, 'TRADE ORDER TEMPLATES', 'NSD Cond Black', 900, 100, 1);
  L.goldText(g, 'TRADE ORDER TEMPLATES', L.S / 2, 150, s1, 'NSD Cond Black', { spacing: 1 });

  // The list panel.
  const px = 60, py = 210, pw = L.S - 120, ph = DEV ? 680 : 760;
  g.save();
  g.shadowColor = 'rgba(0,0,0,0.7)'; g.shadowBlur = 30; g.shadowOffsetY = 10;
  const pbg = g.createLinearGradient(0, py, 0, py + ph);
  pbg.addColorStop(0, 'rgba(46,38,28,0.95)'); pbg.addColorStop(1, 'rgba(30,25,19,0.95)');
  g.fillStyle = pbg; g.beginPath(); g.roundRect(px, py, pw, ph, 8); g.fill();
  g.restore();
  g.lineWidth = 4; g.strokeStyle = L.goldGradient(g, px, py, px + pw, py + ph); g.beginPath(); g.roundRect(px, py, pw, ph, 8); g.stroke();

  const rows = [
    ['wheat', '1. Baltic Grain', 'Food focus, 6 entries, 100%'],
    ['pepper', '2. Spice Imports', 'Profit focus, 12 entries'],
    ['cloth', '3. Cloth Exports', 'Profit focus, 8 entries, 85%'],
    ['iron', '4. Shortages', 'Shortage focus, 3 entries'],
    ['wine', '5. Wine Route', 'Profit focus, 20 entries'],
  ];
  const rh = ph / rows.length;
  rows.forEach(([icon, name, summary], i) => {
    const y = py + i * rh;
    if (i) { g.strokeStyle = 'rgba(214,180,110,0.35)'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(px + 24, y); g.lineTo(px + pw - 24, y); g.stroke(); }
    const ic = L.goods(icon), is = 96, kk = is / Math.max(ic.width, ic.height);
    g.drawImage(ic, px + 26, y + (rh - ic.height * kk) / 2, ic.width * kk, ic.height * kk);
    g.save();
    g.fillStyle = '#f2e7c9'; g.font = '44px "NSD SemiBold"'; g.textBaseline = 'alphabetic';
    g.shadowColor = 'rgba(0,0,0,0.8)'; g.shadowBlur = 4; g.shadowOffsetY = 2;
    g.fillText(name, px + 140, y + rh / 2 - 4);
    g.fillStyle = '#c9b993'; g.font = '27px "Noto Sans"';
    g.fillText(summary, px + 142, y + rh / 2 + 38);
    g.restore();
    button(g, 'Load', px + pw - 170, y + (rh - 62) / 2, 140, 62);
  });
  if (DEV) {
    const size = L.fitSize(g, 'DEV BUILD', 'NSD Cond Black', 600, 84, 4);
    const y = 978;
    g.save();
    g.font = `${size}px "NSD Cond Black"`; g.letterSpacing = '4px'; g.textAlign = 'center';
    const red = g.createLinearGradient(0, y - size * 0.75, 0, y);
    red.addColorStop(0, '#f06a55'); red.addColorStop(0.5, '#c62a1f'); red.addColorStop(1, '#7d130c');
    g.shadowColor = 'rgba(0,0,0,0.8)'; g.shadowBlur = 10; g.shadowOffsetY = 4;
    g.lineJoin = 'round'; g.lineWidth = size * 0.08; g.strokeStyle = '#1c0604'; g.strokeText('DEV BUILD', L.S / 2, y);
    g.shadowColor = 'transparent'; g.fillStyle = red; g.fillText('DEV BUILD', L.S / 2, y);
    g.restore();
  }
  L.save(c, L.work(DEV ? 'out/thumbnail.png' : 'out/thumbnail-release.png'));
})();

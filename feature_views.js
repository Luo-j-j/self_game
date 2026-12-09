// 扩展机制的画面注册表。每个绘制函数只读取该机制的快照。
const seconds = () => performance.now() / 1000;

function drawCrates(ctx, items, glow) {
  const t = seconds();
  for (const {type, x, y, hp, life} of items) {
    if (type === 'crate') {
      ctx.save();
      ctx.translate(x, y);
      ctx.fillStyle = '#00000066';
      ctx.fillRect(-11, -9, 28, 28);
      ctx.fillStyle = '#7d481f';
      ctx.fillRect(-14, -14, 28, 28);
      ctx.fillStyle = '#b67436';
      ctx.fillRect(-12, -12, 24, 24);
      ctx.strokeStyle = '#553013';
      ctx.lineWidth = 1.5;
      ctx.strokeRect(-14, -14, 28, 28);
      ctx.beginPath();
      ctx.moveTo(-12, -12); ctx.lineTo(12, 12);
      ctx.moveTo(12, -12); ctx.lineTo(-12, 12);
      ctx.stroke();
      ctx.fillStyle = '#e3aa63';
      ctx.fillRect(-14, -8, 28, 3);
      ctx.fillRect(-14, 5, 28, 3);
      ctx.fillStyle = '#ffd89a';
      for (const nx of [-11, 11]) for (const ny of [-11, 11]) {
        ctx.beginPath(); ctx.arc(nx, ny, 1.6, 0, Math.PI*2); ctx.fill();
      }
      if (hp === 1) {
        ctx.strokeStyle = '#3b1d0b'; ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(-6, -12); ctx.lineTo(-1, -4); ctx.lineTo(-5, 2);
        ctx.lineTo(3, 9); ctx.lineTo(0, 12);
        ctx.stroke();
      }
      ctx.restore();
    } else if (type === 'weapon') {
      const pulse = .5 + .5 * Math.sin(t * 4);
      const blink = life !== undefined && life < .25 && Math.sin(t * 14) < 0 ? .35 : 1;
      ctx.save();
      ctx.globalAlpha = blink;
      glow(x, y, 19 + pulse * 5, '#ffd36e', .5 + pulse * .35);
      ctx.translate(x, y);
      ctx.rotate(Math.sin(t * 2) * .08);
      ctx.strokeStyle = '#fff1ba';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(0, -17); ctx.lineTo(13, 0); ctx.lineTo(0, 17); ctx.lineTo(-13, 0);
      ctx.closePath(); ctx.stroke();
      ctx.shadowColor = '#ffd36e'; ctx.shadowBlur = 12;
      ctx.strokeStyle = '#fff6d3'; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.moveTo(-9, 9); ctx.lineTo(10, -10); ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.strokeStyle = '#c88a3c'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(-12, 6); ctx.lineTo(-6, 12); ctx.stroke();
      for (let i = 0; i < 4; i++) {
        const a = t * 1.6 + i * Math.PI/2, r = 20 + Math.sin(t*3 + i) * 3;
        ctx.fillStyle = '#fff6c8';
        ctx.fillRect(Math.cos(a)*r - 1, Math.sin(a)*r*.7 - 1, 2, 2);
      }
      ctx.restore();
    }
  }
}

function drawSupply(ctx, items) {
  const t = seconds();
  for (const {x, y} of items) {
    const bob = Math.sin(t*3 + x) * 2;
    ctx.save();
    ctx.translate(x, y + bob);
    ctx.globalAlpha = .22 + .12 * Math.sin(t*4);
    ctx.fillStyle = '#3ddc84';
    ctx.beginPath(); ctx.ellipse(0, 6, 19, 8, 0, 0, Math.PI*2); ctx.fill();
    ctx.globalAlpha = 1;
    ctx.fillStyle = '#0c5b38';
    ctx.fillRect(-11, -11, 22, 22);
    ctx.fillStyle = '#3ddc84';
    ctx.fillRect(-9, -9, 18, 18);
    ctx.strokeStyle = '#d8fff0'; ctx.lineWidth = 1.5;
    ctx.strokeRect(-9, -9, 18, 18);
    ctx.shadowColor = '#7dffc0'; ctx.shadowBlur = 10;
    ctx.fillStyle = '#f2fff8';
    ctx.fillRect(-2, -6, 4, 12); ctx.fillRect(-6, -2, 12, 4);
    ctx.restore();
  }
}

function drawBoost(ctx, items) {
  const t = seconds();
  for (const {x, y, r = 42, life = 1} of items) {
    const alpha = life < .25 ? .35 + .4 * (.5 + .5*Math.sin(t*10)) : 1;
    ctx.save();
    ctx.translate(x, y);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = '#1c6a7a55';
    ctx.beginPath(); ctx.ellipse(0, 4, r, r*.45, 0, 0, Math.PI*2); ctx.fill();
    ctx.strokeStyle = '#78e8f1'; ctx.lineWidth = 2;
    ctx.setLineDash([8, 6]); ctx.lineDashOffset = -t*18;
    ctx.beginPath(); ctx.ellipse(0, 4, r, r*.45, 0, 0, Math.PI*2); ctx.stroke();
    ctx.setLineDash([]);
    for (let i = 0; i < 3; i++) {
      const phase = (t*.65 + i/3) % 1, px = -r*.7 + phase*r*1.4;
      ctx.globalAlpha = alpha * Math.sin(phase*Math.PI) * .9;
      ctx.strokeStyle = '#d6ffff'; ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(px-7, -6); ctx.lineTo(px+1, 0); ctx.lineTo(px-7, 6);
      ctx.stroke();
    }
    ctx.restore();
  }
}

const views = {crates: drawCrates, supply: drawSupply, boost: drawBoost};

export function drawFeatures(ctx, snapshots, glow) {
  for (const [key, view] of Object.entries(views)) {
    if (!snapshots?.[key]) continue;
    ctx.save();
    view(ctx, snapshots[key], glow);
    ctx.restore();
  }
}

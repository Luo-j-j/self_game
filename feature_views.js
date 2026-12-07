// 扩展机制的画面注册表。每个绘制函数只读取该机制的快照。
function drawCrates(ctx, items, glow) {
  for (const {type, x, y} of items) {
    if (type === 'crate') {
      ctx.fillStyle = '#965626';
      ctx.fillRect(x-14, y-14, 28, 28);
      ctx.strokeStyle = '#f8bd6a';
      ctx.lineWidth = 3;
      ctx.strokeRect(x-14, y-14, 28, 28);
      ctx.fillStyle = '#ffca8a';
      ctx.fillRect(x-8, y-3, 16, 3);
    } else if (type === 'weapon') {
      glow(x, y, 17, '#ffcf77', .8);
      ctx.strokeStyle = '#fff1ba';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(x-9, y+9);
      ctx.lineTo(x+9, y-9);
      ctx.stroke();
    }
  }
}

const views = {crates: drawCrates};

export function drawFeatures(ctx, snapshots, glow) {
  for (const [key, view] of Object.entries(views)) {
    if (!snapshots?.[key]) continue;
    ctx.save();
    view(ctx, snapshots[key], glow);
    ctx.restore();
  }
}

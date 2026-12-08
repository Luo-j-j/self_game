// 普攻光效候选画法（只在 /atk_cand 实验页使用，不进游戏）。
// 坐标约定与 attack_frames.js 一致：原点＝攻击原点（脚底上方 15px），+x 朝对手，+y 向下。
// 因此地面在 y≈+15，躯干在 x∈[-13,13]、y∈[-30,0]：所有笔画都不许穿躯干、不许落到地面以下。
import {
  bandAlong, spikeW, line, curve, dust, ring, palmPrint, gloveGhost,
  splash, crossX, spike, lens,
} from './attack_frames.js';

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const ez = (k) => k * k * (3 - 2 * k);
const win = (t, start, peak, end) => (t <= start || t >= end ? 0
  : t < peak ? (t - start) / (peak - start) : (end - t) / (end - peak));

// 沿 x 走一条曲线（y 由函数给），顺便按点数生成宽度表——两者长度必须一致，
// bandAlong 是逐点取宽的，长度不匹配会错位。
function xsPts(x0, x1, n, yAt) {
  const pts = [];
  for (let i = 0; i <= n; i++) {
    const s = i / n;
    pts.push([x0 + (x1 - x0) * s, yAt(s)]);
  }
  return pts;
}

// ---------- 0 梁小岚 · 气劲掌 ----------
// A「叠掌·双印」：两段寸劲走同一条水平线，末端一只手印压在判定线上
function liangA(ctx, t, hue) {
  const a1 = win(t, .02, .13, .32);
  const a2 = win(t, .12, .28, .62);
  const tail = win(t, .34, .48, .86);
  const k = ez(clamp((t - .12) / .28, 0, 1));
  const r1 = 34 + a1 * 8;
  const r2 = 60 + k * 18;
  // 掌根蓄劲：贴身体外侧的一小口气，不进躯干
  ring(ctx, 16, -18, 5 + a1 * 4, 7 + a1 * 5, 1.5, a1 * .4, hue);
  // 第一掌：短促的一记，只有一道掌印和几根指风，不拉长条
  palmPrint(ctx, r1, -18, 1.05, a1);
  for (let i = 0; i < 3; i++) {
    const a = -.5 + i * .5;
    spike(ctx, r1 + 2, -18 + i * 3, r1 + 12 + Math.cos(a) * 6, -18 + i * 3 + Math.sin(a) * 8,
      2.4, a1 * .8, hue, '#dff2ff');
  }
  // 第二掌：主笔，从肩前斜着压到腰腹高度，末端一只手印落在判定线上
  lens(ctx, 20, -15, r2, -6, 13 + a2 * 4, a2, hue);
  palmPrint(ctx, r2 + 3, -6, 1.45, a2);
  line(ctx, r2 - 18, -6, r2 + 1, -6, 2.4, a2 * .85, '#ffffff');
  dust(ctx, r2 * .55, 8, 2, tail * .3, hue);
}

// B「缠丝·旋刺」：双股螺旋拧出去，像钻头——内劲是转着走的
function liangB(ctx, t, hue) {
  const c = win(t, .04, .26, .70);
  const tail = win(t, .30, .46, .84);
  const k = ez(clamp((t - .04) / .30, 0, 1));
  const tip = 50 + k * 28;
  const N = 18;
  // 只拧一圈半：44px 高的人物旁边，圈数一多就糊成一串弹簧，看不出"劲在转"
  const one = [], two = [];
  for (let i = 0; i <= N; i++) {
    const s = i / N;
    const x = 18 + (tip - 18) * s;
    const amp = 15 * (1 - .70 * s);
    const ph = s * 1.5 * Math.PI * 2;
    one.push([x, -12 + Math.sin(ph) * amp]);
    two.push([x, -12 + Math.sin(ph + Math.PI) * amp]);
  }
  bandAlong(ctx, one, spikeW(N, .5, 5.2, .9), c, hue);
  bandAlong(ctx, two, spikeW(N, .5, 4.4, .9), c * .82, hue);
  // 中轴一道细白芯：两股螺旋要有一根"劲"穿过去，否则读成一串弹簧
  line(ctx, 20, -12, tip - 5, -12, 1.6, c * .5, '#ffffff');
  ring(ctx, tip, -12, 9.5, 7.5, 1.6, c * .55, hue, '#ffffff');
  palmPrint(ctx, tip + 5, -12, .8, c * .85);
  dust(ctx, 18 + (tip - 18) * .45, 7, 2, tail * .28, hue);
}

// C「崩拳·气墙」：一整片竖直的风压推出去，前沿一条亮线
function liangC(ctx, t, hue) {
  const push = win(t, .02, .24, .66);
  const tail = win(t, .30, .44, .82);
  const k = ez(clamp((t - .02) / .30, 0, 1));
  const wall = 40 + k * 32;
  const pts = [];
  for (let i = 0; i <= 12; i++) {
    const s = i / 12;
    pts.push([wall - 5 * Math.sin(s * Math.PI), -26 + s * 34]);
  }
  bandAlong(ctx, pts, spikeW(12, .5, 13 + push * 5, 2.5), push * .95, hue);
  line(ctx, wall - 1, -24, wall - 1, 6, 2.4, push * .9, '#ffffff');
  for (let i = 0; i < 2; i++) {
    const y0 = -22 + i * 16;
    curve(ctx, 18, y0, 30 + k * 10, y0 - 6, 42 + k * 14, y0 + 2,
      2.6 - i * .6, push * (.55 - i * .15), hue, '#dff2ff');
  }
  dust(ctx, wall - 18, 11, 3, tail * .4, hue);
}

// ---------- 2 杰登 · 拳击 ----------
// A「连刺·四影」：四只拳套错开起手、一起留在空中——快拳的"一次看到四只拳"
function jadenA(ctx, t, hue) {
  const xs = [30, 44, 58, 72];
  for (let i = 0; i < 4; i++) {
    // 峰值只差一帧，但都留到收势才淡出：不然同一时刻只看得到一只拳
    const a = win(t, .02 + i * .05, .10 + i * .05, .72);
    if (a <= 0) continue;
    const y = -16 - i * 2.2;
    gloveGhost(ctx, xs[i] + a * 4, y, 1.5 - i * .16, a * (.95 - i * .12), hue);
    line(ctx, xs[i] - 14, y, xs[i] - 2, y, 2.4, a * .45, '#fff4cc');
  }
  const last = win(t, .26, .36, .58);
  ring(ctx, 76, -23, 10 + last * 10, 7 + last * 7, 1.8, last * .5, hue);
  dust(ctx, 40, 6, 2, win(t, .40, .52, .88) * .3, hue);
}

// B「直拳·气柱」：一拳到底，中段有一圈激波，落点炸开一朵小十字
function jadenB(ctx, t, hue) {
  const shoot = win(t, .02, .22, .60);
  const shock = win(t, .16, .30, .56);
  const tail = win(t, .32, .46, .84);
  const k = ez(clamp((t - .02) / .26, 0, 1));
  const tip = 44 + k * 32;
  lens(ctx, 18, -14, tip, -14, 9 + shoot * 4, shoot, hue);
  line(ctx, 26, -14, tip - 6, -14, 2.6, shoot * .9, '#ffffff');
  ring(ctx, 40, -14, 4 + shock * 5, 16 + shock * 12, 2, shock * .55, hue, '#fff8e2');
  crossX(ctx, tip + 2, -14, 4 + shoot * 3, 2.2, shoot * .9, '#ffffff');
  gloveGhost(ctx, tip - 2, -14, 1.5, shoot * .95, hue);
  dust(ctx, tip * .5, 8, 3, tail * .35, hue);
}

// C「上勾·斜挑」：从腰下往斜上挑，整条弧挑到下巴高度
function jadenC(ctx, t, hue) {
  const up = win(t, .03, .22, .60);
  const tail = win(t, .28, .42, .82);
  const k = ez(clamp((t - .03) / .28, 0, 1));
  const tipx = 58 + k * 18;
  const pts = xsPts(20, tipx, 18, (s) => 6 - 22 * s * s - 3 * Math.sin(s * Math.PI));
  bandAlong(ctx, pts, spikeW(18, .55, 10 + up * 4, 1), up, hue);
  gloveGhost(ctx, tipx, -16, 1.7, up, hue);
  line(ctx, tipx - 12, -26, tipx + 2, -34, 2.2, up * .5, '#fff4cc');
  dust(ctx, 38, 8, 2, tail * .3, hue);
}

// ---------- 4 火面 · 摔角 ----------
// A「肩撞·气墙」：比梁小岚的更宽更重，上下各顶出一只角
function huomianA(ctx, t, hue) {
  const wind = win(t, .02, .14, .36);
  const push = win(t, .10, .26, .62);
  const settle = win(t, .30, .44, .78);
  const k = ez(clamp((t - .10) / .26, 0, 1));
  const wall = 44 + k * 28;
  ring(ctx, 14, -8, 6 + wind * 6, 10 + wind * 8, 2.2, wind * .45, hue);
  const pts = [];
  for (let i = 0; i <= 14; i++) {
    const s = i / 14;
    pts.push([wall - 4 * Math.sin(s * Math.PI), -28 + s * 38]);
  }
  bandAlong(ctx, pts, spikeW(14, .48, 15 + push * 6, 3), push, hue, '#f0e4ff');
  line(ctx, wall - 4, -26, wall + 6, -33, 2.6, push * .8, '#ffffff');
  line(ctx, wall - 4, 8, wall + 6, 13, 2.6, push * .7, '#ffffff');
  dust(ctx, wall - 20, 12, 4, settle * .5, hue);
}

// B「旋身·横摆」：一条厚实的横弧从肩侧甩到正前方，整条手臂都在里面
function huomianB(ctx, t, hue) {
  const swing = win(t, .04, .24, .62);
  const settle = win(t, .30, .46, .80);
  const k = ez(clamp((t - .04) / .30, 0, 1));
  const tip = 54 + k * 24;
  const pts = xsPts(14, tip, 18, (s) => 2 - 15 * Math.sin(s * Math.PI * .85) - 3 * s);
  bandAlong(ctx, pts, spikeW(18, .55, 12 + swing * 6, 2), swing, hue);
  ring(ctx, tip - 2, -9, 11 + swing * 10, 9 + swing * 7, 2.2, swing * .45, hue);
  dust(ctx, tip * .55, 11, 4, settle * .5, hue);
}

// C「抱摔·合钳」：上下两条手臂合成一把钳子夹到一点，然后炸开
function huomianC(ctx, t, hue) {
  const grab = win(t, .02, .20, .56);
  const burst = win(t, .18, .34, .70);
  const k = ez(clamp((t - .02) / .26, 0, 1));
  const tipx = 52 + k * 20;
  const upper = xsPts(18, tipx, 8, (s) => -28 + 16 * s * s);
  const lower = xsPts(18, tipx, 8, (s) => 10 - 21 * s * s);
  bandAlong(ctx, upper, spikeW(8, .5, 8.5, 1.5), grab, hue);
  bandAlong(ctx, lower, spikeW(8, .5, 8.5, 1.5), grab * .9, hue);
  crossX(ctx, tipx, -12, 5 + burst * 5, 2.6, burst * .9, '#ffffff');
  ring(ctx, tipx, -12, 12 + burst * 13, 10 + burst * 9, 2, burst * .45, hue);
  dust(ctx, tipx * .5, 12, 3, win(t, .34, .48, .82) * .4, hue);
}

// ---------- 5 娜琳 · 泰拳 ----------
// A「正蹬·直踹」：一条笔直的中线，末端一块钝的脚掌拍上去（泰拳最标志的那一脚）
function nalinA(ctx, t, hue) {
  const kick = win(t, .02, .22, .60);
  const tail = win(t, .30, .44, .80);
  const k = ez(clamp((t - .02) / .28, 0, 1));
  const tip = 56 + k * 32;
  lens(ctx, 18, -8, tip, -8, 11 + kick * 5, kick, hue, '#eaffff');
  line(ctx, 24, -8, tip - 8, -8, 2.8, kick * .9, '#ffffff');
  // 脚掌是一块竖着的钝面——尖的就变成刺了
  ctx.save();
  ctx.globalAlpha = kick * .95;
  ctx.fillStyle = '#e8feff';
  ctx.beginPath();
  ctx.ellipse(tip - 2, -8, 3.4, 8 + kick * 3, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
  splash(ctx, tip + 4, -8, kick, kick * .85, hue);
  dust(ctx, tip * .5, 8, 2, tail * .3, hue);
}

// B「双肘·下砸」：两只肘往下砸成一个 V，同时提膝顶上去
function nalinB(ctx, t, hue) {
  const elbow = win(t, .02, .18, .52);
  const knee = win(t, .14, .30, .62);
  const upper = xsPts(22, 70, 4, (s) => -34 + 26 * s * s);
  const lower = xsPts(26, 72, 4, (s) => -18 + 12 * s * s);
  bandAlong(ctx, upper, spikeW(4, .6, 10, 2), elbow, hue);
  bandAlong(ctx, lower, spikeW(4, .55, 7.5, 1.6), elbow * .85, hue);
  crossX(ctx, 72, -7, 5 + elbow * 4, 2.4, elbow * .85, '#ffffff');
  splash(ctx, 70, -8, elbow, elbow * .8, hue);
  spike(ctx, 30, 8, 46, -24, 11, knee, hue, '#e8feff');
  splash(ctx, 48, -26, knee, knee * .8, hue);
  dust(ctx, 46, 12, 3, win(t, .30, .44, .74) * .4, hue);
}

// C「鞭腿·横扫」：比露娜的月牙更平更厚，是整片抽过去的风
function nalinC(ctx, t, hue) {
  const whip = win(t, .02, .24, .64);
  const k = ez(clamp((t - .02) / .28, 0, 1));
  const tip = 62 + k * 26;
  const pts = xsPts(18, tip, 20, (s) => -6 - 10 * Math.sin(s * Math.PI * .7) + 6 * s * s);
  bandAlong(ctx, pts, spikeW(20, .6, 13 + whip * 5, 1.5), whip, hue);
  for (let i = 2; i >= 1; i--) {
    const ghost = xsPts(18, tip - 10, 12, (s) => -2 + i * 5 - 8 * Math.sin(s * Math.PI * .7));
    bandAlong(ctx, ghost, spikeW(12, .6, 6 - i, 1), whip * (.22 - i * .06), hue);
  }
  splash(ctx, tip - 4, -4, whip, whip * .9, hue);
  crossX(ctx, tip, -3, 4 + whip * 4, 2.4, whip * .8, '#ffffff');
  dust(ctx, 40, 10, 3, win(t, .30, .44, .76) * .4, hue);
}

// role → 三个候选。note 会打在验收图上，写清"这一套的读点是什么"。
export const CANDIDATES = {
  0: [
    {key: 'A', name: '叠掌·双印', note: '两段寸劲同一线，末端手印压在判定线上', draw: liangA},
    {key: 'B', name: '缠丝·旋刺', note: '双股螺旋拧出去，劲是转着走的', draw: liangB},
    {key: 'C', name: '崩拳·气墙', note: '一整片竖直风压推出去，前沿一条亮线', draw: liangC},
  ],
  2: [
    {key: 'A', name: '连刺·四影', note: '四只拳套错开叠在一条直线上', draw: jadenA},
    {key: 'B', name: '直拳·气柱', note: '一拳到底，中段激波环，落点小十字', draw: jadenB},
    {key: 'C', name: '上勾·斜挑', note: '从腰下斜挑到下巴，一条上扬的弧', draw: jadenC},
  ],
  4: [
    {key: 'A', name: '肩撞·气墙', note: '更宽更重的风墙，上下各顶出一只角', draw: huomianA},
    {key: 'B', name: '旋身·横摆', note: '一条厚横弧把整条手臂甩进去', draw: huomianB},
    {key: 'C', name: '抱摔·合钳', note: '两条手臂合成钳子夹到一点再炸开', draw: huomianC},
  ],
  5: [
    {key: 'A', name: '正蹬·直踹', note: '笔直一脚到底，末端一块钝脚掌', draw: nalinA},
    {key: 'B', name: '双肘·下砸', note: '两只肘往下砸成 V，同时提膝上顶', draw: nalinB},
    {key: 'C', name: '鞭腿·横扫', note: '更平更厚的整片横风，末端甩水', draw: nalinC},
  ],
};

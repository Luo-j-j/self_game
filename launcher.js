/* 擂台登录器交互：状态轮询、服务启停、地址、玩家账号中心。 */
const $ = id => document.getElementById(id);
const API = '';

async function api(path, body) {
  const opt = body ? {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)} : {};
  const res = await fetch(API + path, opt);
  const data = await res.json();
  if (!res.ok || data.error) throw Error(data.error || ('请求失败 ' + res.status));
  return data;
}

/* ---------- 状态与地址 ---------- */
let status = null;

function renderStatus(s) {
  status = s;
  const on = s.running;
  $('net-pill').className = 'pill ' + (on ? 'on' : 'off');
  $('net-pill').querySelector('span').textContent = on ? '擂台运行中' : '擂台未启动';
  const badge = $('server-badge');
  badge.className = 'badge ' + (on ? (s.managed ? 'on' : 'soft') : 'off');
  badge.textContent = on ? (s.managed ? '运行中' : '外部运行') : '已关闭';
  $('btn-start').disabled = on;
  $('btn-stop').disabled = !s.managed;
  $('server-uptime').textContent = s.managed ? ('已运行 ' + s.uptime + ' 秒') : '';
  renderAddresses(s);
}

function renderAddresses(s) {
  const sel = $('address-select');
  const list = [...s.addresses, s.loopback];
  const prev = sel.value;
  sel.replaceChildren();
  list.forEach((url, i) => {
    const opt = document.createElement('option');
    opt.value = url;
    opt.textContent = i === list.length - 1 ? '本机 (127.0.0.1)' : new URL(url).hostname;
    sel.append(opt);
  });
  // 优先保留用户上次选的网卡，否则默认第一个局域网地址。
  if (list.includes(prev)) sel.value = prev;
  else if (list.length > 1) sel.selectedIndex = 0;
  sel.disabled = !list.length;
  $('btn-copy').disabled = !list.length;
  updateAddressText();
  $('address-note').textContent = s.addresses.length
    ? '共 ' + s.addresses.length + ' 个网卡地址，请选学生实际连接的那一个。'
    : '未检测到局域网地址，可用本机地址双窗口预演。';
}

function updateAddressText() {
  $('address-text').textContent = $('address-select').value || '—';
}

async function refresh() {
  try { renderStatus(await api('/api/status')); }
  catch (e) {
    $('net-pill').querySelector('span').textContent = '登录器未连接';
    $('server-msg').textContent = e.message;
  }
}

/* ---------- 服务启停 ---------- */
$('btn-start').onclick = async () => {
  $('btn-start').disabled = true;
  $('server-msg').textContent = '正在启动…';
  try {
    const s = await api('/api/start', {});
    $('server-msg').textContent = s.message;
    renderStatus(s);
  } catch (e) { $('server-msg').textContent = e.message; }
  finally { $('btn-start').disabled = status?.running; }
};

$('btn-stop').onclick = async () => {
  $('btn-stop').disabled = true;
  $('server-msg').textContent = '正在关闭…';
  try {
    const s = await api('/api/stop', {});
    $('server-msg').textContent = s.message;
    renderStatus(s);
  } catch (e) { $('server-msg').textContent = e.message; }
  finally { refresh(); }
};

/* ---------- 地址与复制 ---------- */
$('address-select').onchange = () => { updateAddressText(); };
$('btn-copy').onclick = async () => {
  const text = $('address-text').textContent;
  if (text === '—') return;
  try {
    await navigator.clipboard.writeText(text);
    $('btn-copy').textContent = '已复制';
    setTimeout(() => $('btn-copy').textContent = '复制', 1500);
  } catch {
    $('address-note').textContent = '复制失败，请手动选中地址复制。';
  }
};

/* ---------- 快速打开 ---------- */
document.querySelectorAll('.link-btn').forEach(btn => {
  btn.onclick = () => {
    if (!status?.running) { alert('请先启动擂台服务。'); return; }
    const useLan = $('use-lan').checked;
    const base = useLan ? ($('address-select').value || status.loopback) : status.loopback;
    // 登录器只保留教师台与决斗大厅两个入口；课堂练习由大厅顶部进入，不在这里重复出现。
    const suffix = {teacher:'teacher', home:'home'}[btn.dataset.target] || '';
    const url = base + suffix;
    // 决斗大厅只带入账号登录态；大厅名称固定使用登录账号名。
    const params = new URLSearchParams();
    if (btn.dataset.target === 'home' && atoken()) {
      params.set('atoken', atoken());
    }
    const finalUrl = params.toString() ? url + '?' + params.toString() : url;
    window.open(finalUrl, '_blank');
  };
});

/* ---------- 账号登录态（供打开决斗大厅时带入） ---------- */
const ATOKEN_KEY = 'arena-atoken';
function atoken() { return localStorage.getItem(ATOKEN_KEY) || ''; }

/* ---------- 初始化 ---------- */
async function init() {
  refresh();
  setInterval(refresh, 3000);
}
init();

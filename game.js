import {request} from './net.js';
import {startRenderer} from './render.js';
'use strict';

const $ = id => document.getElementById(id);
const teacher = location.pathname === '/teacher';
const playerPage = location.pathname === '/';
const canvas = $('world');
const ctx = canvas.getContext('2d', {alpha:false});
const size = {w:1600, h:806};
const modes = {
  join:['进退房间','用学生页加入或退出。此阶段只显示在场状态。'],
  move:['同步移动','用 WASD 移动。攻击和闪避在此阶段关闭。'],
  combat:['命中练习','先在距离外攻击，再靠近测试扣血。'],
  match:['全班对战','90 秒计时，练习分清零。击倒得 1 分。']
};
const shortcuts = {ArrowUp:'up', KeyW:'up', ArrowDown:'down', KeyS:'down',
  ArrowLeft:'left', KeyA:'left', ArrowRight:'right', KeyD:'right'};
const sprites = Array.from({length:6}, (_, i) => image('/assets/fighter-'+i+'.png'));
const ground = image('/assets/arena.jpg');
const keys = new Set();
const touch = {x:0, y:0};   // 触屏摇杆方向，与键盘方向合并后一起发给服务端
const poses = new Map();
let roles = [], teams = {}, players = [], state = null, reached = 0;
let player = null, revision = 0, generation = 0, attackQueued = false, dashQueued = false, seq = 0;
let limit = 30, failures = 0, lastRank = '', logRevision = '';

function image(path){
  const result = new Image();
  result.src = path;
  return result;
}
function color(index){return roles[index]?.[2] || '#8cccf7'}
const wait = delay => new Promise(ok=>setTimeout(ok, delay));

function connectNotice(text){
  $('connection').textContent=text;
  $('connection').hidden=!text;
}
function persist(){
  try{
    if(playerPage && player)sessionStorage.setItem('arena-class',JSON.stringify({...player,seq}));
    else if(playerPage)sessionStorage.removeItem('arena-class');
  }catch{}
}
function dropControls(){
  keys.clear();attackQueued=false;dashQueued=false;
  touch.x=touch.y=0;
  const knob=$('touch-knob');
  if(knob)knob.style.transform='';
}
function joinState(identity, resume=0){
  generation++;
  player=identity;
  seq=resume;
  dropControls();
  $('welcome').hidden=!playerPage||!!player;
  $('player-controls').hidden=!playerPage||!player;
  $('join-error').textContent='';
  document.body.classList.toggle('playing',!!player);
  $('you').textContent=identity?.name || '';
  if(player)document.activeElement?.blur();
  persist();
}
function formControls(){
 const active=dir=>[...keys].some(code=>shortcuts[code]===dir);
 const x=Number(active('right'))-Number(active('left'))+touch.x;
 const y=Number(active('down'))-Number(active('up'))+touch.y;
 return [Math.max(-1,Math.min(1,x)),Math.max(-1,Math.min(1,y))];
}

async function poll(){
  const epoch=generation;
  const started=performance.now();
  try{
    let packet;
    if(player){
      const [dx,dy]=formControls();
      const attack=attackQueued,dash=dashQueued;
      attackQueued=false;dashQueued=false;
      persistSequence(++seq);
      packet=await request('/api/input',{token:player.token,seq,dx,dy,attack,dash});
    }else{
      packet=await request('/api/state');
    }
    if(epoch===generation){
      accept(packet);
      if(failures)connectNotice('');
      failures=0;
    }
  }catch(error){
    if(epoch===generation){
      if(error.status===401){
        joinState(null);
        $('join-error').textContent=error.message;
        connectNotice('');
      }else if(++failures>=3){
        connectNotice('连接暂时中断，正在重试。');
      }
    }
  }finally{
    const gap=player?130:teacher?125:170;
    setTimeout(poll,Math.max(15,gap-(performance.now()-started)));
  }
}

function persistSequence(next){
  // 刷新同一个标签页时沿用席位和递增编号。
  if(next===1 || next%5===0){
    try{sessionStorage.setItem('arena-class',JSON.stringify({...player,seq:next+5}))}catch{}
  }
}

function accept(next){
  if(next.rev<revision){
    // 本机服务重启时版本会从头计数。跨回合较小跳动仍视为旧包。
    if(performance.now()-reached<2500)return;
    poses.clear();
  }
  state=next; revision=next.rev; reached=performance.now();
  players=next.players.map(row=>{
    const [id,name,role,x,y,hp,score,facing,shield,team,bonus]=row;
    return {id,name,role,x,y,hp,score,facing,shield,team,bonus};
  });
  const keys=new Set();
  for(const p of players){
    keys.add(p.id);
    const pos=poses.get(p.id);
    if(!pos || Math.hypot(p.x-pos.x,p.y-pos.y)>180)poses.set(p.id,{x:p.x,y:p.y,xv:0});
  }
  for(const id of poses.keys())if(!keys.has(id))poses.delete(id);
  hud();
}

function hud(){
  const own=players.find(p=>p.id===player?.id);
  if(own)$('you').textContent=own.name+' · '+teams[own.team]+(own.bonus?' · 武器 +'+own.bonus:'');
  $('count').textContent=players.length+' / '+limit;
  $('stage-name').textContent=modes[state.mode]?.[0]||'擂台';
  $('clock').textContent=state.seconds===null?'—':formatSeconds(state.seconds);
  $('timer-caption').textContent=state.mode==='match'?(state.finished?'本轮已结束':'本轮剩余'):'课堂练习';
  $('rank-caption').textContent=state.mode==='match'?'小组积分前三':'小组练习积分';
  $('control-state').textContent=state.finished?'本轮已结束':state.mode==='join'?'等候教师开放移动':
    state.mode==='move'?'本阶段仅开放移动':'K 沿当前移动方向闪避，松键后沿上一次移动方向';
  const rank=state.teams;
  const top=rank.slice(0,3);
  if(JSON.stringify(top)!==lastRank){
    lastRank=JSON.stringify(top);
    $('ranking').replaceChildren();
    for(const [i,[team,name,score]] of top.entries()){
      const item=document.createElement('li'),number=document.createElement('span');
      const label=document.createElement('span'),points=document.createElement('strong');
      item.className='rank';item.style.setProperty('--role-color',color(team-1));
      number.className='rank-num';number.textContent=String(i+1).padStart(2,'0');
      label.className='rank-name';label.textContent=name;points.textContent=score;
      item.append(number,label,points);$('ranking').append(item);
    }
    if(!top.length){
      const empty=document.createElement('li');empty.className='quiet rank-empty';
      empty.textContent='等候玩家加入';$('ranking').append(empty);
    }
  }
  if(state.finished){
    const winning=rank[0]?.[2]||0;
    const tied=rank.filter(x=>x[2]===winning);
    const names=tied.slice(0,3).map(x=>x[0]).join('、');
    $('message-title').textContent=winning?names+(tied.length>3?' 等 '+tied.length+' 人':'')+' 领先':'本轮结束 · 无人得分';
    $('message-detail').textContent=winning?winning+' 分；同分按组号排展示名次':'教师可以重新开始一轮';
  }else if(!players.length){
    $('message-title').textContent='擂台已就绪';
    $('message-detail').textContent=teacher?'在下方教师台查看学生登录地址，或打开玩家页预演。':'进入玩家页后选择角色。';
  }
  $('message').hidden=(!state.finished&&players.length>0)||(playerPage&&!player);
  if(teacher){
    for(const button of document.querySelectorAll('[data-mode]')){
      button.setAttribute('aria-pressed',String(button.dataset.mode===state.mode));
    }
    $('mode-help').textContent=modes[state.mode]?.[1]||'';
  }
}

function formatSeconds(n){
  return String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
}
function buildRoles(){
  for(const [i,[name,style,hue]] of roles.entries()){
    const label=document.createElement('label'), radio=document.createElement('input');
    const graphic=document.createElement('img'), text=document.createElement('span');
    const n=document.createElement('b'), s=document.createElement('span');
    label.className='role';label.style.setProperty('--role-color',hue);
    radio.type='radio';radio.name='role';radio.value=i;radio.className='sr';radio.checked=i===0;
    graphic.alt='';graphic.src='/assets/fighter-'+i+'.png';
    n.textContent=name;s.textContent=style;text.append(n,s);
    label.append(radio,graphic,text);$('role-list').append(label);
  }
}

function initTouch(){
  const stick=$('touch-stick'), knob=$('touch-knob');
  if(!stick||!knob)return;
  let pointer=null;
  const apply=e=>{
    const box=stick.getBoundingClientRect();
    const cx=box.left+box.width/2, cy=box.top+box.height/2;
    const max=Math.max(1,box.width/2-26);
    const dx=e.clientX-cx, dy=e.clientY-cy;
    const length=Math.hypot(dx,dy)||1;
    const k=Math.min(1,max/length);
    knob.style.transform='translate('+(dx*k).toFixed(1)+'px,'+(dy*k).toFixed(1)+'px)';
    const nx=dx/max, ny=dy/max, dead=.3;
    touch.x=Math.abs(nx)>dead?Math.sign(nx):0;
    touch.y=Math.abs(ny)>dead?Math.sign(ny):0;
  };
  const release=()=>{
    pointer=null;touch.x=touch.y=0;knob.style.transform='';
  };
  stick.addEventListener('pointerdown',e=>{
    if(pointer!==null)return;
    pointer=e.pointerId;
    stick.setPointerCapture(e.pointerId);
    e.preventDefault();
    apply(e);
  });
  stick.addEventListener('pointermove',e=>{
    if(e.pointerId===pointer){e.preventDefault();apply(e);}
  });
  for(const type of ['pointerup','pointercancel','lostpointercapture'])
    stick.addEventListener(type,release);
  const press=attack=>e=>{
    e.preventDefault();e.stopPropagation();
    if(!player||!['combat','match'].includes(state?.mode)||state.finished)return;
    if(attack)attackQueued=true;else dashQueued=true;
  };
  $('touch-attack').addEventListener('pointerdown',press(true));
  $('touch-dash').addEventListener('pointerdown',press(false));
}

function initPlayer(){
  initTouch();
  try{
    const saved=JSON.parse(sessionStorage.getItem('arena-class')||'null');
    if(saved?.token)joinState(saved,Number(saved.seq)||0);
    else joinState(null);
  }catch{joinState(null)}
  $('join').disabled=!roles.length;
  $('join-form').addEventListener('submit',async event=>{
    event.preventDefault();
    $('join').disabled=true;
    try{
      const selection=new FormData(event.currentTarget).get('role');
      if(selection===null)throw Error('请先选择角色。');
      const entry=await request('/api/join',{name:$('alias').value,role:Number(selection),team:Number($('team').value)});
      joinState(entry);
    }catch(error){$('join-error').textContent=error.message}
    finally{$('join').disabled=!roles.length}
  });
  $('leave').onclick=async ()=>{
    if(!player)return;
    const prior=player;
    $('leave').disabled=true;
    try{
      await request('/api/leave',{token:prior.token});
      if(player?.id===prior.id)joinState(null);
    }catch(error){
      if(error.status===401)joinState(null);
      else connectNotice('退出请求还未送达。保留页面可重试。');
    }finally{$('leave').disabled=false}
  };
  window.addEventListener('blur',dropControls);
  window.addEventListener('keydown',e=>{
    if(!player||e.ctrlKey||e.metaKey||e.altKey||e.isComposing||
       ['INPUT','SELECT','TEXTAREA','BUTTON'].includes(document.activeElement?.tagName))return;
    if(shortcuts[e.code]){e.preventDefault();keys.add(e.code)}
    if(e.code==='KeyJ'||e.code==='KeyK'){
      e.preventDefault();
      if(!e.repeat&&['combat','match'].includes(state?.mode)&&!state.finished){
        if(e.code==='KeyJ')attackQueued=true;
        else dashQueued=true;
      }
    }
  });
  window.addEventListener('keyup',e=>keys.delete(e.code));
}

function eventText(e){
  if(e.kind==='join')return e.player+' 加入，玩家 #'+e.player_id+'，角色 '+e.role;
  if(e.kind==='leave')return e.player+' 离场 · '+e.reason;
  if(e.kind==='move')return e.player+' 发来方向 {dx:'+e.dx+', dy:'+e.dy+'} · 输入 #'+e.seq;
  if(e.kind==='crate')return e.player+' 击碎箱子';
  if(e.kind==='pickup')return e.player+' 拾取武器 · 攻击 +'+e.bonus;
  if(e.kind==='dash')return e.player+' 闪避位移 {dx:'+e.dx+', dy:'+e.dy+'}';
  if(e.kind==='hit')return e.player+' 命中 '+e.target+' · 距离 '+e.distance+' · 对方生命值 '+e.hp+' · 当前 '+e.score+' 分';
  if(e.kind==='miss')return e.player+' 攻击未命中 · 范围内没有可命中的角色';
  if(e.kind==='regen')return e.player+' 自然回复 +'+e.amount+' 点生命值 · 当前 '+e.hp;
  if(e.kind==='mode')return '教师切换到 '+e.label;
  return '本轮结束，服务端已保留本轮结果';
}
async function teacherLog(){
 while(true){
  if(!document.body.classList.contains('clean')){
    try{
      const {events}=await request('/api/log');
      const sample=events.slice(0,6);
      const stamp=sample.map(e=>e.id).join(',');
      if(stamp!==logRevision){
        logRevision=stamp;$('events').replaceChildren();
        for(const event of sample){
          const item=document.createElement('li');item.textContent=eventText(event);$('events').append(item);
        }
      }
    }catch{}
  }
  await wait(600);
 }
}
async function initTeacher(){
 $('teacher-panel').hidden=false;
 for(const button of document.querySelectorAll('[data-mode]')){
  button.onclick=async ()=>{
   const all=document.querySelectorAll('[data-mode]');
   all.forEach(b=>{b.disabled=true});
   try{accept(await request('/api/mode',{mode:button.dataset.mode}));}
   catch(e){$('http-log').textContent=e.message;}
   finally{all.forEach(b=>{b.disabled=false});}
  };
 }
 $('probe').onclick=async ()=>{
   try{
     const next=await request('/api/state');accept(next);
     const data=next.players.slice(0,2).map(p=>p[1]+' ('+p[3]+', '+p[4]+')').join('、');
     $('http-log').textContent='GET /api/state · 200 · '+next.players.length+' 人 · '+(data||'当前空场');
   }catch(e){$('http-log').textContent='请求失败 · '+e.message}
 };
 $('probe-404').onclick=async ()=>{
   try{await request('/不存在的页面');}
   catch(e){$('http-log').textContent='GET /不存在的页面 · '+(e.status||'连接失败')+' · '+e.message}
 };
 $('clear').onclick=async ()=>{
   try{
     await request('/api/clear',{});$('http-log').textContent='';logRevision='';$('events').replaceChildren();
   }catch(e){$('http-log').textContent=e.message}
 };
 $('fullscreen').onclick=async ()=>{
   document.body.classList.add('clean');window.scrollTo(0,0);
   try{
     if(!document.documentElement.requestFullscreen)throw Error();
     await document.documentElement.requestFullscreen();
   }catch{document.body.classList.remove('clean');window.open('/screen','_blank','noopener');}
 };
 document.addEventListener('fullscreenchange',()=>{
   if(!document.fullscreenElement)document.body.classList.remove('clean');
 });
 try{
   const {urls}=await request('/api/room');
   if(!urls.length){
     $('invite-note').textContent='单机预演或尚未找到局域网地址。可先开两个玩家窗口。';
   }else{
     const select=$('lan-address');
     urls.forEach((addr,i)=>{
       const option=document.createElement('option');option.value=addr;option.textContent=addr;select.append(option);
     });
     const entry=$('join-address');
     const tip=urls.length>1?'有多个地址时，选连接课堂路由器的网卡 IPv4。':'将此地址发给学生，在电脑浏览器输入。';
     const update=()=>{entry.value=select.value;$('invite-note').textContent=tip};
     select.hidden=urls.length===1;
     select.onchange=update;update();
     $('copy-address').onclick=async()=>{
       try{await navigator.clipboard.writeText(entry.value);$('invite-note').textContent='已复制登录地址。'}
       catch{entry.focus();entry.select();$('invite-note').textContent='地址已选中，按 Ctrl+C 复制。'}
     };
     $('invite').hidden=false;
   }
 }catch(e){$('invite-note').textContent=e.message}
 teacherLog();
}

(async()=>{
 try{
  const info=await request('/api/info');
  roles=info.roles;teams=info.teams;limit=info.limit;buildRoles();
  for(const [id,name] of Object.entries(teams)){
    const option=document.createElement('option');option.value=id;option.textContent=name;$('team').append(option);
  }
 }catch{connectNotice('页面未连上本机服务。请确认开房窗口还在。')}
 if(playerPage)initPlayer();
 if(teacher)initTeacher();
  if(location.pathname==='/screen')document.body.classList.add('clean');
 startRenderer({canvas,ctx,size,poses,ground,sprites,color,teacher,showNames:()=>$('names').checked,onError:connectNotice,frame:()=>({player,players,state,reached})});
 poll();
})();

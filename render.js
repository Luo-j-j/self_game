import {drawFeatures} from './feature_views.js';
// Canvas only: accepts server state, draws it, never changes game rules.
export function startRenderer({canvas, ctx, size, poses, ground, sprites, color, teacher, showNames, onError, frame}){
 let player,players,state,reached,clock=performance.now(),sourceError='';
 function changeResolution(){
  const dpr=Math.min(devicePixelRatio||1,1.5);
  const box=canvas.getBoundingClientRect();
  const w=Math.max(1,Math.round(box.width*dpr)), h=Math.max(1,Math.round(box.height*dpr));
  if(w!==canvas.width || h!==canvas.height){canvas.width=w;canvas.height=h}
}
new ResizeObserver(changeResolution).observe(canvas);

function camera(dt){
  const blend=Math.max(.12,1-Math.exp(-dt/65));
  for(const p of players){
    const spot=poses.get(p.id);
    const dx=p.x-spot.x;
    spot.x += dx*blend;spot.y += (p.y-spot.y)*blend;
    spot.xv=dx;
  }
  const scale=Math.min(canvas.width/size.w,canvas.height/size.h);
  return {x:0,y:0,scale,dx:(canvas.width-scale*size.w)/2,dy:(canvas.height-scale*size.h)/2};
}

function circle(x,y,rx,ry){
  ctx.beginPath();ctx.ellipse(x,y,rx,ry,0,0,Math.PI*2);
}
function glow(x,y,r,hue,opacity=1){
  ctx.save();ctx.globalAlpha=opacity;ctx.shadowColor=hue;ctx.shadowBlur=15;
  circle(x,y,r,r*.32);ctx.strokeStyle=hue;ctx.lineWidth=2.5;ctx.stroke();ctx.restore();
}

function sprite(p, now){
  const v=poses.get(p.id), {x,y}=v;
  if(!p.hp)return;
  const hue=color(p.role), img=sprites[p.role], self=p.id===player?.id;
  circle(x,y+2,22,5);ctx.fillStyle='#080d16b3';ctx.fill();
  if(self||p.bonus)glow(x,y+2,23,p.bonus?'#ffd481':hue,.75);
  if(p.shield){
    ctx.save();ctx.setLineDash([3,4]);circle(x,y+1,24,7);
    ctx.strokeStyle='#88effe';ctx.lineWidth=1.5;ctx.stroke();ctx.restore();
  }
  const h=self?48:44, w=img?.naturalWidth ? h*img.naturalWidth/img.naturalHeight:36;
  const walk=Math.abs(v.xv)>2||Math.abs(p.y-v.y)>2 ? Math.sin(now/60)*2:0;
  ctx.save();ctx.translate(Math.round(x),Math.round(y+walk));ctx.scale(p.facing,1);
  ctx.imageSmoothingEnabled=false;
  if(img?.naturalWidth)ctx.drawImage(img,-w/2,-h,w,h);
  else{ctx.fillStyle=hue;ctx.fillRect(-12,-33,24,26);}
  ctx.restore();
  ctx.fillStyle='#0a111d';ctx.fillRect(x-17,y-h-10,34,6);
  ctx.fillStyle=hue;ctx.fillRect(x-16,y-h-9,32*p.hp/100,4);
  ctx.fillStyle='#10192b';
  ctx.fillRect(x+20,y-h-15,17,16);
  ctx.fillStyle=color(p.team-1);
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='700 12px "Microsoft YaHei",sans-serif';
  ctx.fillText(String(p.team),x+28.5,y-h-7);
  if(self || teacher&&showNames()){
    ctx.textAlign='center';ctx.textBaseline='top';ctx.font='700 13px "Microsoft YaHei",sans-serif';
    const wide=ctx.measureText(p.name).width+8;
    ctx.fillStyle='#10192bea';ctx.fillRect(x-wide/2,y+8,wide,17);
    ctx.fillStyle='#edf6ff';ctx.fillText(p.name,x,y+9);
  }
}

function visual(event, now){
  const [kind,age,x,y,role,angle]=event;
  const t=(age+(now-reached)/1000)/.68;
  if(t>=1)return;
  const hue=color(role);
  if(kind==='spawn'||kind==='leave'){
    glow(x,y+2,12+t*36,kind==='spawn'?'#5deaff':'#a8b6e5',1-t);
    ctx.save();ctx.globalAlpha=(1-t)*.62;ctx.fillStyle='#76e6ff';
    for(const n of [-12,0,12])ctx.fillRect(x+n,y-12-20*t,2,12+8*t);
    ctx.restore();
    return;
  }
  ctx.save();
  ctx.translate(x,y);ctx.rotate(angle);
  ctx.globalAlpha=1-Math.min(1,t*1.7);
  if(kind==='dash'){
    ctx.shadowColor='#78e8f1';ctx.shadowBlur=12;ctx.fillStyle='#a9f6ff';
    for(const [y,w,offset] of [[-12,49,11],[0,88,0],[12,62,9]])ctx.fillRect(offset+t*85,y,w,3);
  }else if(kind==='attack'){
    ctx.shadowColor=hue;ctx.shadowBlur=16;ctx.fillStyle='#ffe9a9';
    ctx.beginPath();ctx.moveTo(8,-32);ctx.quadraticCurveTo(76,-35,82,-3);
    ctx.quadraticCurveTo(71,25,10,31);ctx.quadraticCurveTo(71,7,62,-9);
    ctx.quadraticCurveTo(50,-26,8,-32);ctx.fill();
  }else if(kind==='heal'){
    ctx.shadowColor='#8cf0b0';ctx.shadowBlur=14;
    ctx.strokeStyle='#a8ffc9';ctx.lineWidth=3;
    circle(0,-8-t*18,9+t*16,3+t*7);ctx.stroke();
    ctx.fillStyle='#c8ffdd';
    ctx.fillRect(-1.5,-30-t*18,3,10);
    ctx.fillRect(-6,-25.5-t*18,12,3);
  }else{
    ctx.strokeStyle='#fff5cf';ctx.lineWidth=4;ctx.beginPath();
    for(let i=0;i<6;i++){
      const q=i*Math.PI/3, a=8+18*t, b=a+11;
      ctx.moveTo(Math.cos(q)*a,Math.sin(q)*a);ctx.lineTo(Math.cos(q)*b,Math.sin(q)*b);
    }
    ctx.stroke();
  }
  ctx.restore();
}

function animate(now){
  ({player,players,state,reached}=frame());
  const elapsed=Math.max(1,Math.min(150,now-clock));clock=now;
  const view=camera(elapsed);
  ctx.setTransform(1,0,0,1,0,0);
  ctx.fillStyle='#131a25';ctx.fillRect(0,0,canvas.width,canvas.height);
  ctx.translate(view.dx,view.dy);ctx.scale(view.scale,view.scale);ctx.translate(-view.x,-view.y);
  if(ground.naturalWidth)ctx.drawImage(ground,0,0,size.w,size.h);
  else{
    ctx.fillStyle='#282e39';ctx.fillRect(0,0,size.w,size.h);
    if(ground.complete&&!sourceError){sourceError='场地图加载失败';onError(sourceError);}
  }
  drawFeatures(ctx,state?.features,glow);
  for(const p of [...players].sort((a,b)=>a.y-b.y))sprite(p,now);
  if(state)for(const effect of state.fx)visual(effect,now);
  requestAnimationFrame(animate);
}


 requestAnimationFrame(animate);
}

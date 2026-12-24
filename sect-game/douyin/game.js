// 抖音原生 Canvas 试玩。素材与玩法状态分离，生产接口需配置 HTTPS。
const api='http://127.0.0.1:18763/api/',slot='sect-dy-session';
const info=tt.getSystemInfoSync(),screen=tt.createCanvas(),g=screen.getContext('2d');
const w=info.windowWidth,h=info.windowHeight,dpr=info.pixelRatio||1;
screen.width=w*dpr;screen.height=h*dpr;g.scale(dpr,dpr);
const safe=info.safeArea||{},top=Math.max(48,(safe.top||0)+14),bottom=Math.min(h,safe.bottom||h)-10;
let key=tt.getStorageSync(slot)||'',s=null,msg='',busy=false,page='home',buttons=[],selection=0;
const images={},loaded={};
function request(route,data){return new Promise((ok,no)=>tt.request({url:api+route,method:'POST',header:{Authorization:key,'content-type':'application/json'},data,success:r=>{if(r.statusCode===200)return ok(r.data);if(r.statusCode===401&&route==='action'){key='';s=null;if(page!=='warehouse')page='home';tt.removeStorageSync(slot)}no(Error((r.data||{}).error||'操作失败'))},fail:e=>no(Error(e.errMsg||'本机服务未连接'))}))}
async function job(fn){if(busy)return;busy=true;msg='';try{await fn()}catch(e){msg=e.message||e.errMsg||'操作失败'}finally{busy=false;draw()}}
function login(real){job(async()=>{const code=real?await new Promise((ok,no)=>tt.login({force:true,success:r=>r.code?ok(r.code):no(Error('未取得登录凭证')),fail:no})):'';key=(await request('login',{Op:real?'douyin':'guest',Value:code})).token;tt.setStorageSync(slot,key);s=await request('action',{Op:'state'})})}
function act(Op,Value=''){job(async()=>{s=await request('action',{Op,Value})})}
function nav(p){page=p;selection=0;msg='';draw();if(p==='gate'||p==='garden')act('state')}
function nameIt(){tt.showKeyboard({defaultValue:'',maxLength:12,confirmType:'done',multiple:false,fail:()=>{msg='可使用下方试玩宗名';draw()}})}
if(tt.onKeyboardConfirm)tt.onKeyboardConfirm(r=>{if(r.value){tt.hideKeyboard({});act('name',r.value)}});
function pic(k,x,y,W,H){if(!images[k]){const i=tt.createImage();images[k]=i;i.onload=()=>{loaded[k]=true;draw()};i.src='assets/'+k+(k==='home'||k==='garden_scene'?'.jpg':'.png')}const i=images[k];if(!loaded[k])return;const z=Math.min(W/i.width,H/i.height);g.drawImage(i,x+(W-i.width*z)/2,y+(H-i.height*z)/2,i.width*z,i.height*z)}
function text(t,x,y,size=15,color='#284639',limit=w-36){g.fillStyle=color;g.font=size+'px sans-serif';g.fillText(String(t),x,y,Math.max(1,limit))}
const building={'山门':'gate','弟子舍':'dorm','药园':'garden'};
const regionUI=require('./regions.js')({g,w,h,top,bottom,pic,art,text,box,hit,draw,act,clear:()=>{msg=''},reset:()=>{buttons=[]}});
const warehouse=require('./warehouse.js')({g,w,h,top,bottom,box,text,draw,exit:()=>nav('home')});
function openWarehouse(){page='warehouse';buttons=[];warehouse.start()}
function draw(){if(page==='warehouse'){buttons=[];warehouse.paint();return}if(s&&s.Name&&page==='home'){buttons=[];g.fillStyle='#d5cfaa';g.fillRect(0,0,w,h);regionUI.paint(s,msg);if(!regionUI.hasFocus()){box(w-90,top+9,82,34,8,'#385843');text('库房试摆',w-82,top+31,14,'#fff3da',70);hit(w-90,top+9,82,34,openWarehouse)}return}if(s&&s.Name&&page==='garden'&&s.Garden){drawEstate();return}buttons=[];g.fillStyle='#f5f0e5';g.fillRect(0,0,w,h);const home=!s||!s.Name||page==='home',tier=s&&s.Tier?'不入流':'初创';
 text('掌门请收徒  /  '+(s&&s.Name||'开山录'),18,top,20);
 let y=top+22;const hero=Math.max(68,Math.min(210,(bottom-top)*.33));
 if(home){pic('home',10,y,w-20,hero);if(s&&(!s.Name||!s.Students.length))pic('char_lu_qingzhu',w*.66,y,w*.32,hero);else if(!s)pic('char_master',w*.65,y,w*.33,hero);y+=hero+8}
 function line(t,size=15){text(t,18,y+size,size);y+=size+10}
 function btn(t,f,k){const H=Math.max(32,Math.min(42,(bottom-top)/14));g.fillStyle='#355b49';g.fillRect(16,y,w-32,H);if(k)pic(k,19,y+1,H,H-2);text(t,k?24+H:28,y+H*.65,15,'#fff',w-(k?88:56));buttons.push({x:16,y,w:w-32,h:H,f});y+=H+5}
 if(msg)line(msg,12);
 if(!s||!s.Name)btn('库房试摆 · 离线预览',openWarehouse);
 if(!s){line('接手一座旧宗门，从收下第一位弟子开始。');btn('本机试玩',()=>login(false));btn('抖音账号登录',()=>login(true));return}
 if(!s.Students.length){btn('收下开山首徒 · 陆青竹',()=>act('first'));return}
 if(!s.Name){btn('为宗门题名',nameIt);btn('试玩宗名 · 听泉宗',()=>act('name','听泉宗'));return}
 if(page==='home'){line(tier+'宗门　门人 '+s.Students.length+'　招募令 '+s.Tickets);btn('山门 · 看拜山弟子',()=>nav('gate'),'bld_gate_'+(s.Buildings['山门']>=3?'03':'01'));btn('药园 · 派人种药',()=>nav('garden'),'bld_garden_'+(s.Buildings['药园']>=3?'03':'01'));btn('修缮建筑与仙盟递帖',()=>nav('build'),'ico_sect_seal');return}
 if(page==='gate'){line('山门 · 拜山来客',22);const list=s.Gate||[];if(!list.length)line('暂无来客，稍后再来看。');for(const c of list){const id=parseInt(c.ID.slice(0,2),16)%4+1;btn('收下 '+c.Name+' · '+c.Grade,()=>act('admit',c.ID),'char_visitor_0'+id)}btn('查看新来客',()=>act('state'))}
 if(page==='build'){line('宗门修缮',22);for(const [key,n] of [['ico_spirit_stone',s.Stone],['ico_ore',s.Ore],['ico_marrow',s.Marrow]]){const i=['ico_spirit_stone','ico_ore','ico_marrow'].indexOf(key),x=16+i*(w-32)/3;pic(key,x,y,26,26);text(n,x+29,y+19)}y+=34;for(const n of Object.keys(building)){const l=s.Buildings[n];btn(n+' Lv.'+l+(l>=3?'　已达标':'　修缮'),()=>{if(l<3)act('build',n+':'+(l+1))},'bld_'+building[n]+(l>=3?'_03':'_01'))}line('战力 '+(320+s.Students.reduce((a,c)=>a+c.Power,0))+'/800 · 三座建筑均需3级',13);if(!s.Tier)btn('仙盟递帖 · 晋升领10令',()=>act('promote'),'ico_recruit_token');else line('已晋升不入流')}
 if(page==='garden'){line('药园 · 凝露草',22);const a=s.Garden;if(!a){line('请更新本机服务后刷新');btn('刷新',()=>act('state'))}else{const worker=s.Students.find(c=>c.ID===a.Worker),person=s.Students[selection%s.Students.length];pic('bld_garden_'+(s.Buildings['药园']>=3?'03':'01'),16,y,w-32,Math.min(hero,115));y+=Math.min(hero,115)+6;line('在岗：'+(worker?worker.Name:'无人')+'　库房：凝露草 ×'+a.Herbs);line('种子 ×'+a.Seeds+'　催熟卡 ×'+a.Boosts,14);if(!a.Ready){btn('派 '+person.Name+' 照看药园',()=>act('gardenAssign',person.ID));if(s.Students.length>1)btn('换一个指派人选',()=>{selection++;draw()});if(worker)btn(a.Seeds?'播下一袋种子':'买种并播种 · 2灵石',()=>act('gardenSow',String(a.Batch+1)))}else{line('正在生长 · 成熟后自动入库 '+a.Yield+' 株',14);if(a.Boosts)btn('使用新手催熟卡',()=>act('gardenBoost',String(a.Batch)));btn('查看收成',()=>act('state'))}}}
 btn('返回宗门',()=>nav('home'))}
// Scene controls share the same transaction handlers as the previous debug UI.
function box(x,y,W,H,r,fill){r=Math.min(r,W/2,H/2);g.beginPath();g.moveTo(x+r,y);g.arcTo(x+W,y,x+W,y+H,r);g.arcTo(x+W,y+H,x,y+H,r);g.arcTo(x,y+H,x,y,r);g.arcTo(x,y,x+W,y,r);g.closePath();g.fillStyle=fill;g.fill()}
function hit(x,y,W,H,f){buttons.push({x,y,w:W,h:H,f})}
function tag(label,x,y,f,color='#315547'){const W=Math.min(134,Math.max(60,label.length*13+20));box(x-W/2,y-13,W,27,13,color);text(label,x-W/2+10,y+5,13,'#fff6dc',W-16);hit(x-W/2,y-22,W,44,f)}
function art(id){if(!images[id])pic(id,0,0,1,1);return loaded[id]?images[id]:null}
function portrait(c){return c.ID===s.Students[0].ID?'char_lu_qingzhu':'char_visitor_0'+(parseInt(c.ID.slice(0,2),16)%4+1)}
function drawEstate(){buttons=[];const farm=page==='garden',a=s.Garden,cream='#fff5dc',ink='#29493b',ox=16;g.fillStyle='#d5cfaa';g.fillRect(0,0,w,h);
 const t=top+35,foot=bottom-(farm?Math.min(147,h*.24):78),H=Math.max(135,foot-t),bg=art('home');
 // The courtyard uses fixed world coordinates. Grass and sky extend behind the HUD, not blank page space.
 const span=Math.min(w*1.24,H),left=(w-span)/2,sy=t+(H-span)/2;
 const scenery=art('garden_scene');if(scenery){const zoom=Math.max(w/scenery.width,h/scenery.height);g.drawImage(scenery,(w-scenery.width*zoom)/2,(h-scenery.height*zoom)/2,scenery.width*zoom,scenery.height*zoom)}if(bg&&!farm){g.drawImage(bg,left,sy,span,span);g.fillStyle='#ad9c74';g.fillRect(0,sy,w,2);g.fillRect(0,sy+span-2,w,2)}
 box(10,top-28,Math.max(150,Math.min(w-95,238)),52,12,'rgba(32,55,45,.93)');text(farm?'百草园圃':s.Name,22,top-4,20,cream,w-126);text(farm?'宗门产业  /  药园 Lv.'+s.Buildings['药园']:(s.Tier?'不入流':'初创')+'宗门  /  门人 '+s.Students.length,22,top+15,12,'#e4dbb8');
 if(!farm){const p=(x,y)=>[left+x*span,sy+y*span];const gate=p(.365,.78),hall=p(.53,.21),herb=p(.72,.57),size=span*.26;pic('bld_garden_'+(s.Buildings['药园']>=3?'03':'01'),herb[0]-size/2,herb[1]-size*.73,size,size);tag('议事 · 修缮',hall[0],hall[1]+22,()=>nav('build'));tag('药园',herb[0],herb[1]+size*.22,()=>nav('garden'));tag('山门',gate[0],gate[1]+28,()=>nav('gate'));hit(hall[0]-.13*span,hall[1]-.07*span,.26*span,.15*span,()=>nav('build'));hit(herb[0]-size/2,herb[1]-size*.55,size,size*.8,()=>nav('garden'));hit(gate[0]-38,gate[1]-30,76,64,()=>nav('gate'));
 box(10,foot,w-20,bottom-foot,15,cream);text('山中事务',24,foot+24,17,ink);text('点建筑进入 · 去药园安排第一份差事',24,foot+51,14,ink,w-48);
 }else{const worker=s.Students.find(c=>c.ID===a.Worker);const ready=a.Ready,sec=Math.max(0,Math.ceil(ready-Date.now()/1000));const plant=()=>{if(!worker){msg='先点下方门人卡，指派一位弟子';draw()}else if(!ready){act('gardenSow',String(a.Batch+1))}else{act('state')}};
 const size=Math.min(w*1.02,H*.96),cx=w*.5,cy=t+H*.50;const img=art('bld_garden_'+(s.Buildings['药园']>=3?'03':'01')+'_close');if(img)g.drawImage(img,0,img.height*.23,img.width,img.height*.77,cx-size/2,cy-size*.37,size,size*.77);hit(cx-size*.46,cy-size*.34,size*.92,size*.75,plant);
 tag(!worker?'等待指派':!ready?(a.Seeds?'点药畦 · 播种':'买种播下 · 2灵石'):sec?'生长中 · '+sec+'秒':'已成熟 · 点此查看',cx,Math.min(foot-20,cy+size*.34),plant);
 box(12,t+5,Math.min(238,w-24),32,15,'rgba(255,246,218,.94)');text('凝露草 ×'+a.Herbs+'   /   种子 ×'+a.Seeds,23,t+26,14,ink);if(ready&&a.Boosts)tag('催熟 ×'+a.Boosts,w-57,t+62,()=>act('gardenBoost',String(a.Batch)),'#925737');
 box(9,foot,w-18,bottom-foot,14,cream);text('照料门人',22,foot+23,16,ink);text(worker?'在岗 · '+worker.Name:'点人物卡指派',112,foot+23,13,ink,w-195);const people=s.Students,start=Math.floor(selection/3)*3,group=people.slice(start,start+3),cw=(w-40)/3,ph=Math.min(68,bottom-foot-63);
 group.forEach((c,i)=>{const x=16+i*(cw+3),y=foot+32;box(x,y,cw,ph+17,8,c.ID===a.Worker?'#aec5a2':'#e5dfc8');pic(portrait(c),x,y,cw,ph);text(c.Name,x+8,y+ph+12,12,ink,cw-16);hit(x,y,cw,ph+17,()=>act('gardenAssign',c.ID))});if(people.length>3)tag('换一批',w-54,foot+16,()=>{selection=start+3>=people.length?0:start+3;draw()});tag('返回山门',w-60,t-1,()=>nav('home'));
 }if(msg){box(15,foot-48,w-30,35,10,'#70462e');text(msg,24,foot-26,13,cream,w-48)}}
let lastHarvestCheck=0;setInterval(()=>{if((page!=='garden'&&!regionUI.activeGarden())||!s||!s.Garden||!s.Garden.Ready||busy)return;const n=Date.now();if(n>=s.Garden.Ready*1000&&n-lastHarvestCheck>5000){lastHarvestCheck=n;act('state')}else draw()},1000);
tt.onTouchStart(e=>{
 if(page==='warehouse'){warehouse.down(e);return}
 const t=e.touches[0];if(!t||e.touches.length!==1)return;
 const b=buttons.slice().reverse().find(v=>t.clientX>=v.x&&t.clientX<=v.x+v.w&&t.clientY>=v.y&&t.clientY<=v.y+v.h);
 if(b&&(!busy||b.f===openWarehouse))b.f()
});
tt.onTouchMove(e=>{if(page==='warehouse')warehouse.move(e)});
tt.onTouchEnd(e=>{if(page==='warehouse')warehouse.up(e)});
tt.onTouchCancel(()=>{if(page==='warehouse')warehouse.cancel()});
if(tt.onHide)tt.onHide(()=>{if(page==='warehouse')warehouse.cancel()});
if(tt.onShow)tt.onShow(()=>{if(page==='warehouse')draw();else if(key&&!busy)act('state')});draw();if(key)act('state');

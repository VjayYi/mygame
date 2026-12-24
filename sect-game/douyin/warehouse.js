// Offline interaction sample. World coordinates match the 608 x 1080 art reference.
const levels=[1,4,7], shapes={
  1:[[[52,55],[69,47],[69,42],[111,33],[115,30],[118,39],[130,47],[133,49],[127,54],[127,74],[116,79],[111,76],[84,86],[63,82],[57,77],[57,61]]],
  4:[[[39,84],[65,72],[77,67],[84,57],[79,56],[94,49],[95,44],[132,36],[135,32],[138,40],[152,47],[162,46],[162,53],[174,57],[173,72],[111,91],[105,89],[89,96],[96,99],[92,110],[78,115],[42,101],[42,90]]],
  7:[[[39,85],[55,79],[80,88],[93,95],[91,106],[78,112],[42,100]],[[76,58],[91,48],[93,43],[130,36],[134,31],[137,41],[151,48],[160,48],[160,54],[171,57],[181,55],[202,65],[207,72],[202,84],[186,89],[164,81],[162,75],[115,91],[81,79]],[[105,91],[135,82],[153,88],[154,97],[129,108],[111,103]],[[146,98],[170,88],[193,84],[197,90],[188,102],[156,115],[142,109]]]
};
function inside(x,y,p){let yes=false;for(let i=0,j=p.length-1;i<p.length;j=i++){const [a,b]=p[i],[c,d]=p[j];if((b>y)!=(d>y)&&x<(c-a)*(y-b)/(d-b)+a)yes=!yes}return yes}
module.exports=function makeWarehouse({g,w,h,top,bottom,box,text,draw,exit}){
 let level=1,sel=false,finger=null,active=false;const imgs={},failed={};const zoom=Math.min(w/608,h/1080),dx=(w-608*zoom)/2,dy=(h-1080*zoom)/2;
 const lot=[[41,563],[64,551],[137,526],[196,536],[255,569],[246,608],[182,631],[96,630],[45,606]];
 function load(k){if(imgs[k]||failed[k])return;const im=tt.createImage();imgs[k]={im,ready:false};im.onload=()=>{imgs[k].ready=true;if(active)draw()};im.onerror=()=>{failed[k]=true;if(active)draw()};im.src='assets/wh-'+k+'.jpg'}
 function start(){active=true;level=1;sel=false;finger=null;['map',1,4,7].forEach(load);draw()}
 function path(p){g.beginPath();p.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.closePath()}
 const footer=bottom-90;function target(x,y){if(x<94&&y>=top-27&&y<top+14)return 'exit';if(sel&&y>=footer&&y<=bottom){if(y>=footer+38&&x>=12&&x<w-12)return levels[Math.min(2,Math.floor((x-12)/((w-24)/3)))];return 'panel'}if(!imgs.map?.ready||!imgs[level]?.ready)return '';return inside((x-dx)/zoom,(y-dy)/zoom,lot)?'lot':'outside'}
 function paint(){g.fillStyle='#28352e';g.fillRect(0,0,w,h);if(imgs.map?.ready)g.drawImage(imgs.map.im,dx,dy,608*zoom,1080*zoom);if(imgs[level]?.ready)g.drawImage(imgs[level].im,dx+26*zoom,dy+500*zoom,245*zoom,135*zoom);
 if(sel||finger?.key==='lot'){g.save();g.translate(dx+26*zoom,dy+500*zoom);g.scale(zoom,zoom);g.lineJoin='round';for(const p of shapes[level]){path(p);g.fillStyle='rgba(255,219,120,.26)';g.fill();g.strokeStyle='#ffdf80';g.lineWidth=1.8/zoom;g.stroke()}g.restore()}
 box(10,top-26,76,36,8,'#294638');text('‹ 返回',20,top-3,15,'#fff4da',60);const label=Object.keys(failed).length?'贴图加载失败，请重编译':(!imgs.map?.ready||!imgs[level]?.ready)?'加载贴图中…':'库房试摆 · 按住看高亮';box(91,top-26,Math.min(w-100,204),36,8,'#294638');text(label,99,top-3,14,'#fff4da',w-112);
 if(!sel){box(10,bottom-36,w-20,36,8,'#294638');text('点左侧库房：弟子居下一层／与水池相对',19,bottom-13,14,'#fff4da',w-39);return}
 box(8,footer,w-16,90,12,'#fff3db');text('库房 '+level+'级  ·  仅预览，不改存档',20,footer+25,15,'#294638',w-38);levels.forEach((n,i)=>{let cw=(w-24)/3,x=12+i*cw;box(x,footer+38,cw-4,43,7,n===level?'#426346':'#ddd1ae');text(n+'级'+(n===level?' · 当前':''),x+10,footer+64,14,n===level?'#fff4da':'#344336',cw-16)})}
 function cancel(){if(finger){finger=null;draw()}}
 function down(e){if(e.touches.length!==1){cancel();return}let t=e.touches[0];finger={x:t.clientX,y:t.clientY,id:t.identifier,key:target(t.clientX,t.clientY)};draw()}
 function move(e){if(!finger)return;let t=e.touches[0];if(e.touches.length!==1||t.identifier!==finger.id||Math.hypot(t.clientX-finger.x,t.clientY-finger.y)>10)cancel()}
 function up(e){if(!finger)return;let f=finger,t=(e.changedTouches||[])[0];finger=null;if(t&&t.identifier===f.id&&Math.hypot(t.clientX-f.x,t.clientY-f.y)<=10&&target(t.clientX,t.clientY)===f.key){if(f.key==='exit'){active=false;exit();return}if(f.key==='lot')sel=true;else if(f.key==='outside')sel=false;else if(typeof f.key==='number')level=f.key}draw()}
 return {start,paint,down,move,up,cancel};
};

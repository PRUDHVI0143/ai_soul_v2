
// Miso • coordinates are relative to a 320 unit stage
class Reaper {
 constructor(canvas){
  this.el=canvas;this.c=canvas.getContext('2d')
  this.x=this.y=this.tx=this.ty=0;this.mode='idle';this.start=performance.now()
  this.moves=['Dance','Magic orb','Peekaboo','Swoop','Butterfly','Nap']
  this.next=15;this.action='';this.bag=[];this.auto=true
  this.jumpAt=-10;this.near=false
  this.frame=now=>{this.draw((now-this.start)/1000);this.id=requestAnimationFrame(this.frame)}
  this.frame(this.start)
 }
 stop(){cancelAnimationFrame(this.id)}
 look(dx,dy){
  if(dx!==this.dx||dy!==this.dy){this.dx=dx;this.dy=dy;this.wake()}
  const r=Math.hypot(dx,dy),d=Math.sqrt(r*r+2600)
  this.tx=dx/d;this.ty=dy/d

  this.near=r<85
 }
 now(){return (performance.now()-this.start)/1000}
 wake(){this.next=this.now()+15;if(!this.manual)this.action=''}
 play(name,manual=true,t=this.now()){
  if(!this.moves.includes(name))return
  if(manual)this.mode='idle'
  this.action=name;this.manual=manual;this.begin=t
 }
 tap(){this.action='';this.wake();this.jumpAt=(performance.now()-this.start)/1000}
 setState(s){if(['idle','listening','thinking','speaking','sleeping'].includes(s)) {this.mode=s;this.action='';this.wake()}}
 draw(t){
  const c=this.c,k='#401c49',w='#fffefa',pink='#ffb8bc',sin=Math.sin,pi=Math.PI
  const group=(x,y,a,f)=>{c.save();c.translate(x,y);c.rotate(a);f();c.restore()}
  function paint(p,color,line){if(color){c.fillStyle=color;c.fill(p)}if(line){c.strokeStyle=k;c.lineWidth=line;c.stroke(p)}}
  const path=(s,color=k,line=0)=>paint(new Path2D(s),color,line)
  function oval(x,y,a,b,color=k,angle=0,line=0){
   let p=new Path2D();p.ellipse(x,y,a,b,angle,0,2*pi);paint(p,color,line)
  }
  c.setTransform(this.el.width/320,0,0,this.el.height/320,0,0);c.clearRect(0,0,320,320);c.lineCap=c.lineJoin='round'
  if(this.action&&t-this.begin>=6){this.action='';this.next=t+6+Math.random()*6}
  if(this.auto&&this.mode==='idle'&&!this.action&&t>=this.next){
   if(!this.bag.length)this.bag=this.moves.slice()
   this.play(this.bag.splice(Math.floor(Math.random()*this.bag.length),1)[0],false,t)
  }
  const m=this.action,u=m?t-this.begin:0,f=Math.max(0,Math.min(1,u*3,(6-u)*3))
  const dance=m==='Dance',ball=m==='Magic orb',peek=m==='Peekaboo',jump=m==='Swoop',fly=m==='Butterfly'
  const beat=sin(2*pi*u),step=Math.abs(beat),lift=f*step,hide=peek?f*Math.min(1,Math.max(0,.65+sin(pi*u)*1.3)):0
  const arc=(u*1.5)%1,air=4*arc*(1-arc),bx=160+117*Math.cos(pi*u/2),by=66+27*sin(pi*u)
  let sleep=this.mode==='sleeping'||m==='Nap',speak=this.mode==='speaking',think=this.mode==='thinking',listen=this.mode==='listening'
  this.x+=.14*((sleep?0:this.tx)-this.x);this.y+=.14*((sleep?0:this.ty)-this.y)
  let x=this.x,y=this.y,h=t-this.jumpAt,b=sin(t*2.6),hop=h<.52?14*sin(pi*h/.52):0
  if(m){x*=1-f;y*=1-f}
  if(fly){x+=f*(bx-160)/125;y-=f*.85}
  if(ball){x-=f*.95;y+=f*(1-air)}
  const drift=jump?f*15*sin(pi*u):dance?f*10*beat:0
  const rise=7*b-hop+(jump?f*19*sin(2*pi*u):dance?9*lift:sleep?12:0)
  oval(158+drift*.7,280,75+rise*.45,10,'#34203e49')
  const coat='#45464e',shade='#30303e',bone='#fdfcff'
  group(160+drift,148+rise,0,()=>{
   c.scale(.55,.55);c.translate(-313,-282)
   group(287,345,dance?.18*beat*f:jump?-.17*f*Math.cos(pi*u):.025*b,()=>{
    c.translate(-287,-345)
    path('M287 324 Q379 312 420 306 L426 376 L400 369 L403 382 L335 382Z',coat,6)
    path('M350 361 L406 361 L400 369 L402 379 L347 378Z',shade)
    path('M400 329 L430 299 L443 318 L404 348Z',bone,5)
    path('M414 316 L424 327 M408 337 L430 313',null,3)
    group(438,308,-.06+.045*x+(dance?.13*beat*f:.018*b),()=>{
     path('M-3 -129 Q78 -145 106 -59 Q60 -110 -4 -84Z','#99a4b2',6)
     path('M0 -123 Q67 -138 97 -71 Q58 -112 0 -93Z','#d8e0e6')
     path('M45 -126 L31 -100 L51 -98 L62 -120 Z M67 -116 L57 -97 L63 -95 L73 -112Z','#ffffff99')
     path('M-8 -131 Q-8 -146 7 -137 L8 50 Q0 62 -8 51Z','#aa6e56',5)
     path('M-4 -132 L-3 -29 L0 -49 L0 -132Z','#edb98a')
     oval(0,0,20,20,bone,0,5)
     for(let i=0;i<3;i++)oval(9,-12+i*12,12,6,bone,-.2,4)
     oval(-8,-4,7,15,bone,-.7,5)
    })
    group(263,368,-.11*b+(dance?.68*beat*f:ball?.38*f*(1-2*air):fly?.39*f:0),()=>{
     path('M0 -22 L-78 12 L-62 74 L-44 55 L-41 64 L16 33Z',coat,6)
     path('M-61 70 L-64 35 L-41 45 L0 21 L-41 60 L-44 52Z',shade)
     path('M-58 18 L-96 16 L-95 37 L-54 38Z',bone,5)
     path('M-93 25 L-56 28',null,4)
     group(-99,23,ball?-.9:this.near?.26*sin(t*9):0,()=>{
      for(let i=-1;i<=1;i++)group(-6,0,i*.49,()=>{
       oval(-16,0,21,7,bone,0,5);path('M-21 -6 L-21 6',null,3)
      })
      oval(0,0,17,19,bone,.3,5)
      oval(5,-17,8,19,bone,-.5,5);path('M-7 -21 L7 -26',null,3)
     })
    })
    path('M264 320 Q271 406 245 461 L277 442 L281 460 L303 440 L318 463 L341 434 L349 444 L357 424 L378 441 Q369 357 336 317Z',coat,6)
    path('M252 455 L277 420 L285 437 L300 426 L319 452 L338 407 L349 419 L359 405 L372 432 L356 421 L348 440 L340 430 L318 458 L303 435 L283 455 L278 438Z',shade)
    path('M295 417 Q334 400 335 376 Q316 404 295 417',k)
   })
   group(270,247,-.055+.09*x+.025*b+(dance?.13*f*beat:listen?.12:sleep?-.13:0),()=>{
    c.translate(-270,-247)
    path('M132 216 Q70 227 97 202 C127 184 134 85 249 85 Q353 80 411 216 C455 313 348 340 308 371 Q231 366 184 354 Q106 333 132 216Z',coat,7)
    path('M95 210 C132 185 138 94 252 89 Q349 85 403 210 Q333 97 253 99 Q165 99 115 202Z','#90939d')
    oval(266,109,28,11,'#94969e',.14);oval(314,120,12,7,'#858792',.3)
    path('M98 214 Q130 210 150 174 Q131 220 132 254 Q147 344 235 343 L317 351 L401 286 Q368 344 307 367 L188 351 Q112 333 135 211Z',shade)
    path('M164 243 Q197 144 245 133 C306 119 408 192 398 267 Q393 313 307 357 L208 346 Q143 339 164 243Z',k,5)
    group(273+x*12,249+y*10+hide*19,.018*x,()=>{
     c.globalAlpha=1-hide
     path('M-109 11 C-81 -112 28 -140 100 -46 Q116 -26 113 -5 Q137 47 60 48 L56 69 L42 73 L36 61 L37 77 L23 81 L18 68 L18 83 L4 86 L-2 73 L-2 86 L-18 88 L-26 69 Q-86 96 -96 49Z','#c6c6cf',6)
     path('M-106 13 Q-76 -88 10 -81 Q78 -78 109 -17 L111 -4 Q132 40 57 43 L54 66 L43 68 L34 53 L34 74 L24 77 L15 60 L15 79 L6 82 L-5 65 L-5 82 L-16 83 L-25 64 Q-83 88 -93 47Z',bone)
     for(const side of [-1,1])group(7+side*55,5-side*10,-.18,()=>{
      if(sleep||h<.56||t%4.5>4.32||dance&&step>.91)path(sleep?'M-26 1 Q0 27 26 1':'M-25 6 Q0 -24 25 6',null,9)
      else{
       oval(0,0,36,38,k,side*-.31)
       oval(x*16,y*16,9,12,'#a2f6df')
       oval(x*16-3,y*16-4,4,5,w)
      }
     })
     path('M0 39 Q4 9 12 24 Q32 45 13 40 L9 37 Q-2 50 0 39')
     if(speak)oval(8,58,13,7+5*sin(17*t),k,-.15)
     if(hide>0){c.globalAlpha=hide;for(const side of [-1,1])oval(side*44,0,8,10+3*sin(7*u),"#a2f6df")}
    })
   })
  })
  group(0,0,0,()=>{
   c.globalAlpha=f
   if(dance)for(let j=0;j<3;j++){
    let v=(u*.86+j/3)%1
    group(j===1?277:38+9*sin(8*v),145-110*v,.22*sin(7*v),()=>{
     c.globalAlpha=f*sin(pi*v);let col=['#9061dc','#f66789','#00a68c'][j]
     oval(0,0,7,5,col,-.4);path('M4 0 V-22 L17 -17 L17 -11 L8 -15 V0Z',col)
    })
   }
   if(ball)group(35,177-80*air,u*3,()=>{
    oval(0,0,28,28,'#8d60ed33');oval(0,0,20,20,'#9366da',0,2.5)
    path('M0 -16 Q2 -2 15 0 Q2 2 0 16 Q-2 2 -15 0 Q-2 -2 0 -16',w)
    oval(28,0,3,3,k);oval(-28,0,3,3,k)
   })
   if(fly)group(bx,by,.35*sin(5*u),()=>{
    c.scale(.68+.31*sin(25*u),1)
    for(let side of [-1,1]){
     oval(9*side,6,7,8,'#ff7c98',0,2)
     oval(10*side,-6,9,13,'#ffc356',side*.6,2)
     oval(12*side,-8,3,3,w)
    }
    oval(0,0,3,10)
   })
  })
  if(think||listen||speak||sleep){
   group(261,42,0,()=>{
    oval(-19,15,5,5,w,0,2);oval(0,0,26,21,w,0,2.6)
    for(let i=-1;i<=1;i++){
     if(think)oval(i*11,-3*sin(t*6-i),3,3)
     else if(!sleep)oval(i*9,0,3,8+5*sin(t*9+i*2),listen?'#00896e':'#7863da')
    }
    if(sleep){c.fillStyle=k;c.font='bold 17px Arial';c.fillText('Zz',-10,6)}
   })
  }
  if(h<1.2)group(257,114-h*56,.24,()=>{c.globalAlpha=Math.min(1,(1.2-h)*3);path('M0 12 C-33 -8 -9 -23 0 -10 C9 -23 33 -8 0 12','#ff6686')})
 }
}
window.Reaper=Reaper

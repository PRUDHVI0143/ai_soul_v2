
// Kiki • coordinates are relative to a 320 unit stage
class Kitten {
 constructor(canvas){
  this.el=canvas;this.c=canvas.getContext('2d')
  this.x=this.y=this.tx=this.ty=0;this.mode='idle';this.start=performance.now()
  this.moves=['Dance','Yarn','Peekaboo','Hops','Butterfly','Nap','Wave','Stretch']
  this.next=15;this.action='';this.bag=[];this.auto=true
  this.wag=0;this.phase=0;this.drowsy=0;this.last=0;this.jumpAt=-10;this.near=false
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
 wake(){this.next=this.now()+15;if(!this.manual&&this.action&&!this.fade){this.fade={name:this.action,start:this.now()};this.action=''}}
 play(name,manual=true,t=this.now()){
  if(!this.moves.includes(name))return
  if(manual)this.mode='idle'
  this.fade=null;this.action=name;this.manual=manual;this.begin=t
 }
 tap(){this.fade=null;this.action='';this.wake();this.jumpAt=(performance.now()-this.start)/1000}
 setState(s){if(['idle','listening','thinking','speaking','sleeping'].includes(s)) {this.mode=s;this.fade=null;this.action='';this.wake()}}
 draw(t){
  const c=this.c,k='#1d151b',w='#fffefa',pink='#ffb8bc',sin=Math.sin,pi=Math.PI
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
  const clamp=v=>Math.max(0,Math.min(1,v)),ease=v=>clamp(v)**2*(3-2*clamp(v))
  const dt=Math.max(0,Math.min(.08,t-this.last)),follow=rate=>1-Math.exp(-rate*dt)
  this.last=t
  if(this.fade&&t-this.fade.start>.27)this.fade=null
  const m=this.action||this.fade?.name,u=m?Math.max(0,t-this.begin):0,f=ease(Math.min(u,6-u)/.42)*(this.fade?ease(1-(t-this.fade.start)/.27):1)
  const dance=m==='Dance',ball=m==='Yarn',peek=m==='Peekaboo',jump=m==='Hops',fly=m==='Butterfly',wave=m==='Wave'
  const stretch=m==='Stretch'?f*ease((u-.3)/1.3)*ease((5.8-u)/1.6):0
  const beat=sin(2*pi*u*.85),step=Math.abs(beat),hide=peek?f*ease(.55+.84*sin(pi*u)):0
  const arc=u%1,air=4*arc*(1-arc),bx=160+115*Math.cos(pi*u/2),by=68+33*sin(pi*u)
  let sleep=this.mode==='sleeping'||m==='Nap',speak=this.mode==='speaking',think=this.mode==='thinking',listen=this.mode==='listening'
  const h=t-this.jumpAt
  this.drowsy+=((sleep?1:0)-this.drowsy)*follow(5)
  const rest=this.drowsy
  this.wag+=((sleep?0:h<1||this.near||dance||wave?1:.17)-this.wag)*follow(6)
  this.phase+=dt*(3+10*this.wag)
  this.x+=follow(11)*((sleep?0:this.tx)-this.x);this.y+=follow(11)*((sleep?0:this.ty)-this.y)
  let x=this.x*(1-f),y=this.y*(1-f),b=sin(t*2.55)
  if(fly){x+=f*(bx-160)/120;y+=f*(by-116)/75}
  if(ball){x-=f*.93;y+=f*(.94-.54*air)}
  const sway=dance?f*beat:0
  const phase=jump?u%1:h,weight=jump?f:1
  const flight=clamp((phase-.16)/.54),hop=weight*4*flight*(1-flight)*(jump?23:18)
  const squash=weight*(Math.exp(-(((phase-.105)/.067)**2))+.8*Math.exp(-(((phase-.75)/.075)**2)))
  const scaleY=1-.074*squash-.13*stretch-.082*rest+.009*b-.026*sway*sway
  const scaleX=1+.052*squash+.045*stretch
  const wag=.195*this.wag*sin(this.phase)+.04*sin(t*3)
  const fur='#877b7e', blush='#f8939e'
  this.greet=(this.greet||0)+follow(8)*((!m&&this.mode==='idle'&&(this.near||h<1.1)?1:0)-(this.greet||0))
  const hello=this.greet,happy=hello>.45||wave||dance||h<1
  const hearts=wave?f:hello
  const heart=(X,Y,r,z)=>group(X,Y,r,()=>{
   c.scale(z,z);path('M0 20 C-49 3 -21 -31 0 -14 C21 -31 49 3 0 20Z','#ed203c',2.6)
  })
  oval(164,290,66-hop*.7,6,'#49374922')
  group(160+9*sway,285-hop,0,()=>{
   c.scale(.96*scaleX,.96*scaleY);c.translate(-164,-284)
   const flick=sin(t*2.3)*5+wag*40
   group(204,265,.015*flick,()=>{
    path('M-17 -8 C30 1 39 -14 39 -36 C38 -60 76 -60 71 -32 C70 -25 60 -24 58 -32 Q56 -41 54 -35 Q55 18 -11 12Z',fur,3.7)
   })
   const limb=(sx,sy,mx,my,ex,ey,r)=>{
    c.beginPath();c.moveTo(sx,sy);c.quadraticCurveTo(mx,my,ex,ey)
    c.strokeStyle=k;c.lineWidth=2*r+7;c.stroke();c.strokeStyle=fur;c.lineWidth=2*r;c.stroke()
   }
   for(const side of [-1,1]){
    const kick=Math.max(0,side*sway)*15+hop*.36
    group(164+side*28,264-kick,side*kick*.033,()=>{
     path('M-14 -11 L-14 5 Q-23 19 -11 20 L11 20 Q23 19 14 5 L14 -11Z',fur,3.5)
    })
   }
   path('M126 183 Q107 219 117 255 Q121 274 164 270 Q207 274 211 255 Q221 219 202 183Z',fur,3.6)
   oval(164,240,28,25,'#998e90')
   const tilt=.08*x+.16*sway+(listen?.14:0)-rest*.12+.23*hello+.15*(wave?f:0)
   group(164+6*x,137+5*y+2*b+13*rest+19*stretch,tilt,()=>{
    const ear=5*Math.pow(Math.max(0,sin(3*t)),12)*sin(12*t)+squash*6
    const half='M0 -62 Q22 -62 41 -57 Q75 '+(-93+ear)+' 79 '+(-77+ear)+' Q87 -58 86 -26 Q100 -6 95 17 C114 12 112 31 98 31 Q108 43 91 42 Q100 56 79 52 Q54 77 0 77'
    for(const side of [-1,1])group(0,0,0,()=>{
     c.scale(side,1);path(half,fur,3.8)
     path('M52 -51 Q72 -72 72 -62 L75 -34Z','#aa8588')
     path('M58 -50 L68 -53 L70 -62 M95 17 L90 21',null,3)
    })
    path('M-5 -60 H5 V75 H-5Z',fur)
    group(9*x,10+7*y,0,()=>{
     for(const side of [-1,1])group(side*46,-4,0,()=>{
      if(happy||sleep||t%4.3>4.15||hide>.8){
       c.strokeStyle=k;c.lineWidth=7;c.stroke(new Path2D(sleep?'M-10 0 Q0 8 10 0':'M-10 0 Q0 -7 10 0'))
      }else{oval(0,0,7,10,k);oval(x*3-1,y*4-3,2.8,3,w)}
      oval(side*3,12,9,3,'#f5a1aa88')
     })
     if(happy||speak||jump||h<.7)group(0,8,0,()=>{
      c.scale(1,speak?.65+.32*sin(18*t):.94+.06*sin(t*9))
      path('M-14 0 Q-13 29 0 28 Q13 28 14 0Z','#b72c4c',3)
      path('M-11 16 Q0 9 11 16 Q10 28 0 28 Q-9 28 -11 16Z','#ff9da9',2.8)
     })
     path('M-16 3 Q-15 16 0 5 Q15 16 16 3',null,3.5)
    })
   })
   for(const side of [-1,1]){
    const left=side<0,sx=164+side*42,sy=222
    let px=164+side*55,py=249
    const reach=(v,X,Y)=>{px+=v*(X-px);py+=v*(Y-py)}
    if(left)reach(hello,90+8*sin(t*9),160+4*sin(t*8))
    if(wave&&left)reach(f,82+17*sin(u*10),153+8*sin(20*u))
    if(peek)reach(hide,164+side*46,143)
    if(dance)reach(f,155+side*76,206+side*52*beat)
    if(fly&&side*(bx-160)>0)reach(f*ease(Math.abs(bx-160)/100),160+side*93,137+20*sin(4*u))
    if(ball&&left)reach(f,78+20*air,248-37*air)
    if(jump)reach(hop/23,154+side*84,198)
    if(stretch)reach(stretch,148+side*79,271)
    if(sleep)reach(rest,157+side*18,248)
    limb(sx,sy,(sx+px)/2+side*5,(sy+py)/2+3,px,py,10)
    oval(sx,sy,14,14,fur)
   }
  })
  if(hearts)group(0,0,0,()=>{
   c.globalAlpha=hearts
   for(let side of [-1,1])heart(159+side*58+3*sin(2*t),36+side*3+4*sin(t*3+side),side*.2,.89+.05*sin(t*4+side))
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
   if(ball)group(46-7*air,259-91*air,u*4,()=>{
    oval(0,0,21,21,'#ef5986',0,2.5)
    c.strokeStyle='#941e55';c.lineWidth=2
    c.stroke(new Path2D('M-19 -7 Q-9 6 10 17 M-15 -14 Q-3 2 16 12 M-8 -19 Q7 0 20 5 M-1 -20 Q9 -9 19 -6 M-6 6 L-15 12 M-1 11 L-9 17 M5 15 L0 20'))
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
window.Kitten=Kitten

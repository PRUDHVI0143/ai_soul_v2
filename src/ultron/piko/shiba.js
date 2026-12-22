
// Mochi • coordinates are relative to a 320 unit stage
class Shiba {
 constructor(canvas){
  this.el=canvas;this.c=canvas.getContext('2d')
  this.x=this.y=this.tx=this.ty=0;this.mode='idle';this.start=performance.now()
  this.moves=['Dance','Ball','Peekaboo','Hops','Butterfly','Nap','Wave','Stretch']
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
  const c=this.c,k='#713d3b',w='#fffefa',pink='#ffb8bc',sin=Math.sin,pi=Math.PI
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
  const dance=m==='Dance',ball=m==='Ball',peek=m==='Peekaboo',jump=m==='Hops',fly=m==='Butterfly',wave=m==='Wave'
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
  const cream='#fff9ed',gold='#ffc37e'
  function blend(y1,y2,a,b){let g=c.createLinearGradient(0,y1,0,y2);g.addColorStop(0,a);g.addColorStop(1,b);return g}
  oval(161,288,94-hop*.8,9,'#81453725')
  group(160+8*sway,152-hop,0,()=>{
   c.translate(0,134);c.scale(.68*scaleX,.68*scaleY);c.translate(-223,-407)
   const fur=blend(164,411,'#ffd48b','#ec8e59')
   group(306,372,wag-.15*stretch,()=>{
    c.translate(-306,-372)
    path('M276 401 Q379 404 388 329 Q394 314 387 305 Q393 276 372 270 Q372 250 362 256 Q338 218 296 246 L264 292Z',fur,5)
    path('M298 248 Q335 221 361 260 Q367 251 370 273 Q392 278 384 307 Q394 345 358 370 Q378 343 358 324 Q374 294 349 285 Q351 251 298 248',cream)
    path('M301 331 Q348 336 344 300 Q352 317 345 323',null,3)
   })
   path('M108 213 Q91 345 146 391 Q221 411 304 403 C351 367 312 242 278 202Z',fur,5)
   path('M278 316 Q238 335 249 383',null,3)
   path('M113 229 Q145 347 187 350 Q227 348 269 221Z',cream)
   path('M115 231 Q160 296 196 305 L258 247Z','#e7b89d99')
   group(193,215,.06*x+.1*sway,()=>{
    c.translate(-193,-215)
    group(280,207,.10*sin(2.55*t-.6)+.17*sway-.009*hop+.22*squash,()=>{
     path('M-11 4 Q12 -36 55 -30 Q57 2 22 4 Q39 10 47 25 L22 33Z','#e32637',4)
    })
    path('M105 216 Q127 262 196 290 Q262 245 285 204Z','#ff4a4e',4)
    path('M110 220 Q164 266 255 235 L282 206Z','#c52335')
   })
   group(190+10*x+9*sway-17*stretch,143+8*y+3*b+32*rest+41*stretch+6*hide,.11*x+.14*sway+.12*stretch-.17*rest+(listen?.16:wave?.13*f:0),()=>{
    c.translate(-190,-143)
    const twitch=8*Math.pow(Math.max(0,sin(t*3.6)),16)*sin(t*16)+squash*10
    const outline='M99 113 Q96 67 116 43 Q125 38 151 55 Q164 51 180 52 Q176 39 192 51 Q216 52 231 57 Q270 46 290 54 Q300 61 291 121 Q310 174 304 189 C275 235 129 262 83 201 Q65 176 99 113Z'.replace('116 43','116 '+(43+twitch)).replace('290 54','290 '+(54+.7*twitch))
    path(outline,blend(43,222,'#ffb46c','#ffda91'))
    path('M104 104 Q106 67 119 47 Q130 54 130 73 L123 70 L126 76 Q114 80 104 104 M249 77 Q275 51 289 57 Q294 80 286 115 Q267 101 264 87 L257 89 L261 81Z',blend(51,109,'#f79883',cream))
    c.save();c.clip(new Path2D(outline))
    group(x*11,y*7,0,()=>{
     path('M49 182 Q77 128 135 142 Q168 126 202 141 Q278 123 331 164 L316 266 L59 263Z',cream)
     for(let side of [-1,1]){
      const ex=173+side*41
      let blush=c.createRadialGradient(ex+side*10,134,0,ex+side*10,134,25)
      blush.addColorStop(0,'#ff8076bb');blush.addColorStop(1,'#ff807600')
      oval(ex+side*10,134,25,21,blush)
      oval(ex-side*5,114,6,4,cream,-side*.53)
      group(ex,129,0,()=>{
       if(sleep||t%4.4>4.22||h<.6||dance&&step>.8)path(sleep?'M-9 0 Q0 7 9 0':'M-9 2 Q0 -9 9 2',null,4)
       else{oval(0,0,10,9,k);oval(x*4-2,y*3-3,3,3,w)}
      })
     }
     path('M157 144 Q168 138 179 144 Q179 150 168 153 Q158 151 157 144')
     if(speak||((dance||jump||wave)&&f>.25)||h<.65){
      let a=speak?9+5*sin(t*19):11+2*sin(10*t)
      oval(169,163+a*.55,13,a,k);oval(169,167+a,9,a*.8,'#ff8187')
     }
     path('M141 157 Q140 172 168 162 Q198 174 199 156',null,3)
    })
    c.restore();path(outline,null,5)
   })
   for(const side of [-1,1]){
    const left=side<0
    const shoulder=184+side*53
    let px=184+side*34,py=384,show=0
    function reach(amount,X,Y){px+=(X-px)*amount;py+=(Y-py)*amount;show=amount}
    if(peek)reach(hide,173+side*41,140)
    if(wave&&left)reach(f,66+22*sin(10*u),202+9*sin(20*u))
    if(dance)reach(f*(.52+.46*side*beat),184+side*100,187+17*sin(11*u))
    if(fly&&side*(bx-160)>0)reach(f*ease(Math.abs(bx-160)/110),185+side*114,180+24*sin(4*u))
    if(ball&&left)reach(f,91+41*air,344-36*air)
    if(jump)reach(hop/36,184+side*77,286)
    if(stretch){reach(stretch,142+side*48,400);show=0}
    const elbowX=shoulder+side*(3+18*show), elbowY=306+10*show
    c.beginPath();c.moveTo(shoulder,274);c.quadraticCurveTo(elbowX,elbowY,px,py)
    c.lineWidth=57;c.strokeStyle=k;c.stroke();c.lineWidth=50;c.strokeStyle=fur;c.stroke()
    group(px,py,side*show*.23,()=>{
     oval(0,0,30,23+7*show,cream,0,3.6)
     c.globalAlpha=1-show
     path('M-9 15 L-9 21 M9 15 L9 21',null,2.5)
     c.globalAlpha=show
     oval(0,6,12,9,'#ed9988')
     for(let j=-1;j<=1;j++)oval(j*13,-10+4*j*j,5,6,'#ed9988')
    })
   }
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
   if(ball)group(35-6*air,260-81*air,u*4,()=>{
    const impact=Math.exp(-((Math.min(arc,1-arc)*18)**2));c.scale(1+.08*impact,1-.09*impact)
    oval(0,0,21,21,'#a2c94b',0,2.6)
    for(let a of [-1,1])group(0,0,a===1?0:pi,()=>{
     c.strokeStyle=w;c.lineWidth=3;c.stroke(new Path2D('M-16 -12 Q0 0 16 -12'))
    })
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
window.Shiba=Shiba

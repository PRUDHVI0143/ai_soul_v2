
// Piko • coordinates are relative to a 320 unit stage
class Panda {
 constructor(canvas){
  this.el=canvas;this.c=canvas.getContext('2d')
  this.x=this.y=this.tx=this.ty=0;this.mode='idle';this.start=performance.now()
  this.moves=['Dance','Bounce','Peekaboo','Jumping jacks','Butterfly','Nap']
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
  const c=this.c,k='#111119',w='#fffefa',pink='#ffb8bc',sin=Math.sin,pi=Math.PI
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
  const dance=m==='Dance',ball=m==='Bounce',peek=m==='Peekaboo',jump=m==='Jumping jacks',fly=m==='Butterfly'
  const beat=sin(2*pi*u),step=Math.abs(beat),lift=f*step,hide=peek?f*Math.min(1,Math.max(0,.65+sin(pi*u)*1.3)):0
  const arc=(u*1.5)%1,air=4*arc*(1-arc),bx=160+117*Math.cos(pi*u/2),by=66+27*sin(pi*u)
  let sleep=this.mode==='sleeping'||m==='Nap',speak=this.mode==='speaking',think=this.mode==='thinking',listen=this.mode==='listening'
  this.x+=.14*((sleep?0:this.tx)-this.x);this.y+=.14*((sleep?0:this.ty)-this.y)
  let x=this.x,y=this.y,h=t-this.jumpAt,b=sin(t*2.6),hop=h<.52?14*sin(pi*h/.52):0
  if(m){x*=1-f;y*=1-f}
  if(fly){x+=f*(bx-160)/125;y-=f*.85}
  if(ball){x+=f*.93;y+=f*(1-air)}
  if(jump)hop+=lift*23
  const sway=dance?beat*f:0
  oval(160,289,69-hop*.6,8,'#23203922')
  group(12*sway,-hop+(dance?6*lift:0),0,()=>{
   for(let side of [-1,1])oval(160+side*(33+(jump?lift*24:0)),251-18*Math.max(0,side*sway),24,37,k,side*.06-side*(jump?lift*.5:0))
   group(0,b*1.6,0,()=>{
    for(let side of [-1,1]){
     if(peek)continue
     let arm=.38+.018*b+.06*(this.near?1:0)
     if(dance)arm+=f*(1.08+side*beat*.87)
     if(jump)arm+=lift*1.99
     if(fly)arm+=f*Math.max(0,side*(bx-160)/117)*1.9
     if(ball&&side===1)arm+=f*(.43+.78*air)
     group(160+side*49,169,-side*arm,()=>{
      oval(0,24,18,43)
     })
    }
    oval(160,201,63,62)
    path('M105 204 C113 170 207 170 215 204 C224 233 196 258 160 258 C124 258 96 233 105 204',w)
    group(160+x*5,113+y*5+2*b+(sleep?10:0),x*.05+.18*sway+(listen?.08:0),()=>{
     oval(-64,-44,25,25);oval(64,-44,25,25)
     path('M-78 2 C-78 -38 -43 -67 0 -67 C43 -67 78 -38 78 2 C78 42 47 59 0 59 C-47 59 -78 42 -78 2Z',w,4.6)
     group(x*8,y*6,0,()=>{
      for(let s of [-1,1]){
       oval(s*50,23,14,12,pink)
       oval(s*34,5,16,20,k,-s*.48)
       let blink=sleep||hide>.9||(dance&&step>.74)||h<.58||t%4.1>3.94||t%7.3>7.15
       group(s*33,6,0,()=>{
        if(blink) {
         c.strokeStyle=w;c.lineWidth=3;c.stroke(new Path2D(sleep?'M-7 0 Q0 7 7 0':'M-7 2 Q0 -6 7 2'))
        }else{
         oval(0,0,8.6,9.6,w);oval(x*2.9,y*3.2,7,7.6,'#15131e');oval(x*2.9-2,y*3.2-3,2.6,2.6,w)
        }
       })
      }
      path('M-7 14 C-9 9 9 9 7 14 Q0 24 -7 14')
      if(speak||dance||jump||h<.58){let a=speak?6+4*sin(17*t):9;oval(0,22+a*.45,8,a);oval(0,22+a,5,a*.37,'#ff859a')}
      else path('M0 17 V21 C-1 27 -10 28 -13 23 M0 21 C1 27 10 28 13 23',null,3.5)
     })
    })
    if(peek)for(let side of [-1,1]){
     group(160+side*51,170,side*hide*2.81-side*.38*(1-hide),()=>{
      oval(0,27,18,44);oval(0,51,20,22)
     })
    }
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
   if(ball)group(275,268-62*air,u*4,()=>{
    oval(0,0,20,20,'#ff9063',0,2.8)
    path('M-19 0 H19 M0 -19 V19 M-14 -14 Q-4 0 -14 14 M14 -14 Q4 0 14 14',null,1.8)
    oval(-8,-9,4,2,w,-.6)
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
   group(260,57,0,()=>{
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
window.Panda=Panda

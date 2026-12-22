const {app,BrowserWindow,screen,ipcMain,Menu}=require('electron')
const path=require('path'),fs=require('fs')

const cfgFile=path.join(__dirname,'piko.json')
const signal=(name,cb)=>fs.writeFile(path.join(__dirname,name),String(Date.now()),()=>cb&&cb())
const modes=['idle','listening','thinking','speaking','sleeping']
const CHARACTERS={
 piko:{id:'piko',label:'Piko (Panda)',title:'Piko • Panda companion',quitLabel:'Quit Piko',lookX:.5,lookY:.36,moves:['Dance','Bounce','Peekaboo','Jumping jacks','Butterfly','Nap']},
 miso:{id:'miso',label:'Miso (Reaper)',title:'Miso • Reaper companion',quitLabel:'Quit Miso',lookX:.43,lookY:.42,moves:['Dance','Magic orb','Peekaboo','Swoop','Butterfly','Nap']},
 mochi:{id:'mochi',label:'Mochi (Shiba)',title:'Mochi • Shiba companion',quitLabel:'Quit Mochi',lookX:.4,lookY:.3,moves:['Dance','Ball','Peekaboo','Hops','Butterfly','Nap','Wave','Stretch']},
 kiki:{id:'kiki',label:'Kiki (Kitten)',title:'Kiki • Kitten companion',quitLabel:'Quit Kiki',lookX:.5,lookY:.5,moves:['Dance','Yarn','Peekaboo','Hops','Butterfly','Nap','Wave','Stretch']}
}
const normalizeChar=id=>{const k=String(id||'').trim().toLowerCase();return CHARACTERS[k]?k:'piko'}

function clampBounds(area,raw){
 const size=[128,200,300].includes(raw?.size)?raw.size:200
 const defX=area.x+area.width-size-25,defY=area.y+area.height-size-20
 const rawX=Number.isFinite(raw?.x)?raw.x:defX,rawY=Number.isFinite(raw?.y)?raw.y:defY
 const x=Math.min(Math.max(area.x,rawX),area.x+Math.max(0,area.width-size))
 const y=Math.min(Math.max(area.y,rawY),area.y+Math.max(0,area.height-size))
 return {x:Math.round(x),y:Math.round(y),size,auto:raw?.auto!==false,character:normalizeChar(raw?.character)}
}

function loadCfg(area){
 try{return clampBounds(area,JSON.parse(fs.readFileSync(cfgFile,'utf8')))}
 catch{return clampBounds(area,{})}
}

function saveCfg(win,size,auto,character){
 try{
  const b=win.getContentBounds()
  fs.writeFileSync(cfgFile,JSON.stringify({x:b.x,y:b.y,size,auto,character}),'utf8')
 }catch{}
}

if(!app.requestSingleInstanceLock())app.quit()
else app.whenReady().then(async()=>{
 const area=screen.getPrimaryDisplay().workArea
 const init=loadCfg(area)
 let initialChar=init.character
 try{
  const txt=fs.readFileSync(path.join(__dirname,'character.txt'),'utf8').trim().toLowerCase()
  if(CHARACTERS[txt])initialChar=txt
 }catch{}
 const win=new BrowserWindow({
  width:init.size,height:init.size,x:init.x,y:init.y,title:CHARACTERS[initialChar].title,
  minWidth:init.size,maxWidth:init.size,minHeight:init.size,maxHeight:init.size,
  frame:false,transparent:true,alwaysOnTop:true,resizable:false,skipTaskbar:true,show:false,
  webPreferences:{preload:path.join(__dirname,'preload.js'),contextIsolation:true,sandbox:true,nodeIntegration:false}
 })
 win.webContents.setWindowOpenHandler(()=>({action:'deny'}))
 win.webContents.on('will-navigate',e=>e.preventDefault())
 await win.loadFile('index.html')
 const send=(...v)=>win.webContents.send('panda',...v)
 let size=init.size,auto=init.auto,drag=null,last='',lastChar=initialChar,mode='idle',character=initialChar
 const lockBounds=(x,y,n)=>win.setBounds({x:Math.round(x),y:Math.round(y),width:n,height:n})
 const resizeCompanion=n=>{
  const b=win.getContentBounds(),d=size-n
  size=n
  win.setMinimumSize(1,1)
  win.setMaximumSize(9999,9999)
  lockBounds(b.x+d/2,b.y+d,n)
  win.setMinimumSize(n,n)
  win.setMaximumSize(n,n)
  saveCfg(win,size,auto,character)
 }
 function setCharacter(next,fromUser=false){
  const id=normalizeChar(next)
  character=id
  lastChar=id
  const meta=CHARACTERS[id]
  win.setTitle(meta.title)
  send('character',id)
  if(fromUser){
   saveCfg(win,size,auto,character)
   fs.writeFile(path.join(__dirname,'character.txt'),id,()=>signal('char.txt'))
  }
 }
 send('auto',auto)
 send('character',character)
 win.showInactive()
 lockBounds(init.x,init.y,size)
 function setMode(s){if(modes.includes(s)){mode=s;send('mode',s)}}
 ipcMain.on('down',()=>{drag={start:screen.getCursorScreenPoint(),pos:win.getContentBounds(),moved:false,lastX:null,lastY:null}})
 ipcMain.on('up',()=>{
  if(drag){
   if(drag.moved)saveCfg(win,size,auto,character)
   else{send('tap');signal('tap.txt')}
  }
  drag=null
 })
 ipcMain.on('menu',()=>{
  const meta=CHARACTERS[character]||CHARACTERS.piko
  Menu.buildFromTemplate([
   {label:'Open Soul',click:()=>signal('open.txt')},
   {type:'separator'},
   {label:'Companion',submenu:Object.values(CHARACTERS).map(c=>({label:c.label,type:'radio',checked:character===c.id,click:()=>setCharacter(c.id,true)}))},
   {label:'Play a move',submenu:meta.moves.map(label=>({label,click:()=>{setMode('idle');send('play',label)}}))},
   {label:'Play after 15 seconds',type:'checkbox',checked:auto,click:item=>{auto=item.checked;send('auto',auto);saveCfg(win,size,auto,character)}},
   {type:'separator'},
   ...modes.map(s=>({label:s[0].toUpperCase()+s.slice(1),type:'radio',checked:mode===s,click:()=>setMode(s)})),
   {type:'separator'},
   ...[128,200,300].map(n=>({label:n+' px',type:'radio',checked:size===n,click:()=>resizeCompanion(n)})),
   {type:'separator'},
   {label:'Hide widget',click:()=>signal('hide.txt')},
   {label:meta.quitLabel,click:()=>app.quit()}
  ]).popup({window:win})
 })
 const tick=setInterval(()=>{
  const pt=screen.getCursorScreenPoint()
  if(drag){
   const dx=pt.x-drag.start.x,dy=pt.y-drag.start.y
   if(Math.hypot(dx,dy)>4)drag.moved=true
   if(drag.moved){
    const nx=Math.round(drag.pos.x+dx),ny=Math.round(drag.pos.y+dy)
    if(nx!==drag.lastX||ny!==drag.lastY){
     drag.lastX=nx;drag.lastY=ny
     lockBounds(nx,ny,size)
    }
   }
  }
  const r=win.getContentBounds(),meta=CHARACTERS[character]||CHARACTERS.piko
  send('look',pt.x-r.x-size*meta.lookX,pt.y-r.y-size*meta.lookY)
 },33)
 const poll=setInterval(()=>{
  fs.readFile(path.join(__dirname,'state.txt'),'utf8',(err,data)=>{
   if(!err&&!win.isDestroyed()&&data!==last){last=data;setMode(data.trim().toLowerCase())}
  })
  fs.readFile(path.join(__dirname,'character.txt'),'utf8',(err,data)=>{
   const next=(data||'').trim().toLowerCase()
   if(!err&&!win.isDestroyed()&&CHARACTERS[next]&&next!==lastChar){
    lastChar=next
    setCharacter(next,false)
    saveCfg(win,size,auto,next)
   }
  })
 },150)
 win.on('closed',()=>{clearInterval(tick);clearInterval(poll);app.quit()})
})

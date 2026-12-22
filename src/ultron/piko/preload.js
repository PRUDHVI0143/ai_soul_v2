const {contextBridge,ipcRenderer}=require('electron')
contextBridge.exposeInMainWorld('pikoHost',{
 receive:fn=>ipcRenderer.on('panda',(_, ...args)=>fn(...args)),
 down:()=>ipcRenderer.send('down'),up:()=>ipcRenderer.send('up'),menu:()=>ipcRenderer.send('menu')
})

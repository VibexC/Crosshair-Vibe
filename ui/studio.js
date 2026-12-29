const $=id=>document.getElementById(id), on=(id,fn)=>$(id).onclick=fn
let items=[],state={},draft,historyStack=[],tool='draw',filter=0,drag=false,bindTarget=null,toastTimer,queue=Promise.resolve()
function toast(s){$('toast').textContent=s;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,2400)}
window.addEventListener('unhandledrejection',e=>toast(e.reason.message||String(e.reason)))
function call(op,data=null){
 const next=queue.then(async()=>{let r=await window.pywebview.api.request(op,data);if(r.error)throw Error(r.error);return r.value})
 queue=next.catch(()=>{});return next
}
function button(parent,label,fn,cls=''){let b=document.createElement('button');b.textContent=label;b.onclick=fn;b.className=cls;parent.append(b);return b}
function key(v){return ({9:'Tab',13:'Enter',27:'Esc',32:'Space'})[v]||(v>=112&&v<=123?'F'+(v-111):v?String.fromCharCode(v):'Set key')}
function status(s){
 state=s;$('visible').setAttribute('aria-checked',s.visible);$('toggle').textContent='Toggle · '+key(s.toggle)
 $('status').textContent=(s.visible?'Visible':'Hidden')+'   /   '+(s.active||'No preset').replaceAll('_',' ')
}
function setView(list){
 $('edit').hidden=list;$('list').hidden=!list
 $('editor').classList.toggle('on',!list);$('library').classList.toggle('on',list)
 $('hint').textContent=list?'Select a crosshair to use it':'Right-click to erase'
 if(list)tiles()
}
function render(c,d,grid=false){
 const ctx=c.getContext('2d'),n=d.grid,t=c.width/n
 ctx.clearRect(0,0,c.width,c.height)
 if(grid){let b=12+Number($('brightness').value)*1.6;ctx.fillStyle='rgb('+b+','+(b+3)+','+(b+5)+')';ctx.fillRect(0,0,c.width,c.height)}
 const w=(d.outline_width??1)*c.width/256
 ctx.fillStyle=d.outline||'#000'
 if(w)for(let p of d.cells)ctx.fillRect(p.x*t-w,p.y*t-w,t+2*w,t+2*w)
 for(let p of d.cells){ctx.fillStyle=p.color;ctx.fillRect(p.x*t,p.y*t,t,t)}
 if(grid)for(let i=0;i<=n;i++){ctx.fillStyle=i===n/2?'#edb56f99':'#ffffff28';ctx.fillRect(i*t,0,1,c.height);ctx.fillRect(0,i*t,c.width,1)}
}
let pending=false
function refresh(send=true){
 render($('board'),draft,true);render($('preview'),draft)
 $('preview').style.opacity=1-draft.transparency/100
 $('actual').textContent=Math.max(4,Math.floor(draft.base_size*draft.scale/100))+' px  ·  '+draft.cells.length+' filled cells'
 $('alpha').textContent=draft.transparency+'%';$('undo').disabled=!historyStack.length
 for(let b of $('grids').children)b.classList.toggle('selected',+b.dataset.n===draft.grid)
 if(send&&!pending){pending=true;requestAnimationFrame(()=>{pending=false;call('edit',structuredClone(draft))})}
}
function load(d){
 historyStack=[];draft=structuredClone(d||{name:'Custom',grid:16,cells:[]})
 draft.base_size??=64;draft.scale??=100;draft.transparency??=0;draft.outline_width??=1;draft.outline||='#000000'
 for(let [id,k] of Object.entries(fields))$(id).value=draft[k]
 $('color').value=draft.cells[0]?.color||'#59ed95'
 refresh(false)
}
const fields={name:'name',size:'base_size',scale:'scale',opacity:'transparency',outline:'outline',width:'outline_width'}
for(let [id,k] of Object.entries(fields))$(id).oninput=()=>{draft[k]=['outline','name'].includes(id)?$(id).value:Number($(id).value);refresh()}
function remember(){historyStack.push(structuredClone(draft.cells));if(historyStack.length>40)historyStack.shift()}
function paint(e){
 if(!drag)return
 const r=$('board').getBoundingClientRect(),n=draft.grid,x=Math.floor((e.clientX-r.left)*n/r.width),y=Math.floor((e.clientY-r.top)*n/r.height)
 if(x<0||y<0||x>=n||y>=n)return
 draft.cells=draft.cells.filter(p=>p.x!==x||p.y!==y)
 if(tool==='draw'&&e.buttons!==2)draft.cells.push({x,y,color:$('color').value})
 refresh()
}
$('board').onpointerdown=e=>{remember();drag=true;e.target.setPointerCapture(e.pointerId);paint(e)}
$('board').onpointermove=paint;$('board').onlostpointercapture=()=>drag=false;$('board').oncontextmenu=e=>e.preventDefault()
for(let t of ['draw','erase'])on(t,()=>{tool=t;for(let v of ['draw','erase'])$(v).classList.toggle('selected',t===v)})
on('undo',()=>{if(historyStack.length){draft.cells=historyStack.pop();refresh()}})
on('clear',()=>{remember();draft.cells=[];refresh()})
on('recolor',()=>{remember();draft.cells.forEach(p=>p.color=$('color').value);refresh()})
$('brightness').oninput=()=>refresh(false);$('brightness').onchange=()=>call('brightness',+$('brightness').value)
for(let n of [16,24,32,48,64,80,96,128,160,192,256])$('size').add(new Option(n+' px',n))
for(let n of [25,50,75,100,125,150,200,300,400,500])$('scale').add(new Option(n+'%',n))
for(let n of [4,8,16,32])button($('grids'),n+'×'+n,()=>{
 let delta=(n-draft.grid)/2
 draft.cells=draft.cells.map(p=>({...p,x:p.x+delta,y:p.y+delta})).filter(p=>p.x>=0&&p.y>=0&&p.x<n&&p.y<n)
 draft.grid=n;historyStack=[];refresh()
}).dataset.n=n
for(let n of [0,4,8,16,32])button($('filters'),n?n+'×'+n:'All',()=>{filter=n;tiles()}).dataset.n=n
function tiles(){
 for(let b of $('filters').children)b.classList.toggle('selected',+b.dataset.n===filter)
 $('tiles').replaceChildren()
 let shown=items.filter(d=>(!filter||d.grid===filter)&&d.name.replaceAll('_',' ').toLowerCase().includes($('search').value.toLowerCase().replaceAll('_',' ')))
 $('count').textContent=shown.length+' designs'
 for(let d of shown){
  const box=document.createElement('div'),c=document.createElement('canvas'),b=document.createElement('b'),row=document.createElement('div')
  box.className='tile'+(d.name===state.active?' active':'');row.className='row'
  c.width=c.height=128;render(c,d);b.textContent=d.name.replaceAll('_',' ');b.title=d.name
  box.append(c,b,row);$('tiles').append(box)
  c.onclick=async()=>{status(await call('select',d.name));load({...d,base_size:state.size,scale:state.scale,transparency:state.transparency});tiles()}
  button(row,'Edit',async()=>{await c.onclick();load(d);setView(false);refresh()})
  button(row,key(state.binds[d.name]),()=>capture(d.name),'space')
  button(box,'×',()=>dialog('Delete crosshair?',d.name,'Delete',async()=>{await call('delete',d.name);await reload()}),'remove').title='Delete'
 }
}
function dialog(title,desc,label,action,importing=false){
 $('title').textContent=title;$('desc').textContent=desc;$('ok').textContent=label;$('ok').hidden=!label
 $('file').hidden=$('code').hidden=!importing;$('file').value=$('code').value=''
 $('ok').onclick=async()=>{await action();$('modal').close()}
 $('modal').showModal();call('typing',true)
}
$('modal').onclose=()=>{bindTarget=null;call('typing',false)}
on('cancel',()=>$('modal').close())
function capture(name){bindTarget=name;dialog('Assign key',name?'Press a letter, number or function key. Delete clears the binding.':'Press a key to toggle the overlay.','')}
document.onkeydown=async e=>{
 if(bindTarget===null||e.key==='Escape')return
 e.preventDefault()
 let v=e.keyCode
 if(v===46&&bindTarget)v=0
 else if(!((v>=48&&v<=57)||(v>=65&&v<=90)||(v>=112&&v<=123)||[9,13,32].includes(v)))return
 status(await call('bind',{name:bindTarget,key:v}));$('modal').close();tiles()
}
document.addEventListener('focusin',e=>{if(e.target.matches('input:not([type]),input[type=number],textarea'))call('typing',true)})
document.addEventListener('focusout',()=>{if(!$('modal').open)call('typing',false)})
window.onblur=()=>call('typing',false)
on('toggle',()=>capture(''));on('visible',async()=>status(await call('visible',!state.visible)))
on('editor',()=>setView(false));on('open',()=>setView(true));on('library',()=>setView(true));$('search').oninput=tiles
on('min',()=>call('minimize'));on('close',()=>call('close'))
on('save',async()=>{await call('save',draft);await reload();toast('Saved '+state.active)})
on('scan',async()=>{await call('scan');await reload();toast('Library refreshed')})
on('copy',async()=>{await call('copy',draft);toast('Crosshair code copied')})
on('import',()=>dialog('Import crosshair','Paste a code or choose a PNG or JSON file.','Import',async()=>{
 let f=$('file').files[0],d
 if(f&&f.size>5000000)throw Error('Choose a file smaller than 5 MB')
 if(f&&/\.png$/i.test(f.name)){
  let image=await new Promise((ok,no)=>{let r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(f)})
  d=await call('png',{name:f.name.slice(0,-4),image,grid:draft.grid})
 }else d=await call('import',f?await f.text():$('code').value.trim())
 load(d);refresh()
},true))
async function reload(){
 let result=await call('library');items=result.items;status(result.state);$('brightness').value=state.brightness
 let d=items.find(i=>i.name===state.active)
 load(d&&{...d,base_size:state.size,scale:state.scale,transparency:state.transparency});tiles()
}
window.addEventListener('pywebviewready',async()=>{
 await reload()
 setInterval(async()=>{let s=await call('status');if(s.active!==state.active){await reload()}else status(s)},500)
})


on('licenses',()=>call('licenses'))
on('github',()=>call('github'))

'use strict'
const el = id => document.getElementById(id)
const art = el('art'), depth = el('depth'), select = el('frame'), ids = el('id')
const fmt = n => n.toLocaleString('en-US')
const five = i => String(i).padStart(5,'0')
const labels = {0:'Opening',2780:'Aisle',9099:'Doorway',9100:'Doorway',9101:'Doorway',11022:'Ending'}
const loaded = new Map(Object.entries(proofFiles.samples).map(([i,text]) => [+i,text]))
const original = new Map()
let frame = 9100, mode = 'full', zoom = 1, origin = [0,0], drag
let svg, paths = [], raw, requested = 0, noticeTimer
function notice(text) {
  clearTimeout(noticeTimer)
  el('notice').textContent = text
  el('notice').hidden = false
  noticeTimer = setTimeout(()=>{ el('notice').hidden = true },5500)
}
function choices() {
  const options = [...loaded.keys()].sort((a,b)=>a-b).map(n =>
    new Option(five(n)+(labels[n] ? ' · '+labels[n] : '.svg'), n))
  select.replaceChildren(...options)
  select.value = frame
  el('prev').disabled = select.selectedIndex <= 0
  el('next').disabled = select.selectedIndex === select.options.length-1
}
function position() {
  if (!svg) return
  const [width,height] = [6144/zoom,2576/zoom]
  origin = [Math.min(Math.max(0,origin[0]),6144-width),Math.min(Math.max(0,origin[1]),2576-height)]
  svg.setAttribute('viewBox',[...origin,width,height].join(' '))
  art.toggleAttribute('data-zoomed',zoom>1)
  for (const b of document.querySelectorAll('[data-zoom]')) b.setAttribute('aria-pressed',zoom===+b.dataset.zoom)
}
function magnify(value) {
  const change = 1/zoom-1/value
  origin = [origin[0]+3072*change,origin[1]+1288*change]
  zoom = value
  position()
}
function selected() { return paths[ids.selectedIndex] }
function show() {
  if (!paths.length) return
  art.dataset.mode = mode
  for (const b of document.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed',mode===b.dataset.mode)
  let changed = false
  const chosen = selected()
  paths.forEach((p,i)=>{
    p.classList.toggle('off',mode==='one' ? p!==chosen : i>=+depth.value)
    if (p.getAttribute('fill') !== original.get(p)) changed = true
  })
  depth.disabled = mode==='one'
  el('depthValue').textContent = (mode==='one' ? 1 : depth.value)+' / '+paths.length
  const color = chosen.getAttribute('fill')
  el('color').value = color
  el('hex').textContent = color.toUpperCase()
  el('undo').disabled = color===original.get(chosen)
  const name = chosen.getAttribute('id')
  const opacity = chosen.getAttribute('fill-opacity')
  const d = chosen.getAttribute('d')
  el('snippet').textContent = '<path id="'+name+'" fill="'+color+'"'+
    (opacity ? ' fill-opacity="'+opacity+'"' : '')+' d="'+d.slice(0,88)+'…"/>'
  el('tip').textContent = mode==='one' ? 'The highlighted shape is '+name+'. Use the path selector below to inspect a different one.'
    : +depth.value===0 ? 'All paths are hidden. The remaining rectangle has one solid fill, '+svg.querySelector('rect').getAttribute('fill')+'.'
    : mode==='wire' ? 'Each line follows the boundary of an actual filled shape. Zoom in and drag to explore.'
    : changed ? 'You changed a fill in this view. Restore drawing resets the original colors and layers.'
    : 'Drag left to remove the fills one at a time. At zero, only a solid rectangle remains.'
  el('match').textContent = changed ? 'Original verified · preview edited' : 'Original SHA-256 verified'
  el('match').classList.toggle('changed',changed)
}
async function openFrame(i) {
  const id = ++requested
  try {
    if (!loaded.has(i)) throw new Error('Choose a loaded frame first.')
    const item = loaded.get(i)
    const bytes = typeof item==='string' ? new TextEncoder().encode(item) : new Uint8Array(await item.arrayBuffer())
    const hash = await crypto.subtle.digest('SHA-256',bytes)
    const hex = [...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,'0')).join('')
    if (id!==requested) return
    if (hex !== proofFiles.hashes[i]) throw new Error(five(i)+'.svg differs from the published frame. It was not loaded.')
    const text = new TextDecoder().decode(bytes)
    const drawing = new DOMParser().parseFromString(text,'image/svg+xml').documentElement
    const children = [...drawing.children]
    if (drawing.localName!=='svg' || children[0]?.localName!=='title' || children[1]?.localName!=='rect'
      || !children.slice(2).every(p=>p.localName==='path') || drawing.querySelectorAll('*').length!==children.length)
      throw new Error('Unexpected drawing structure.')
    const first = paths.length===0
    const oldPath = selected()?.getAttribute('id')
    const lastDepth = first || +depth.value===paths.length ? children.length-2 : Math.min(+depth.value,children.length-2)
    frame = i
    raw = bytes
    svg = document.importNode(drawing,true)
    paths = [...svg.querySelectorAll('path')]
    original.clear()
    for (const p of paths) original.set(p,p.getAttribute('fill'))
    ids.replaceChildren(...paths.map(p=>new Option(p.id,p.id)))
    if (paths.some(p=>p.id===oldPath)) ids.value = oldPath
    else ids.selectedIndex = Math.min(9,paths.length-1)
    const count = paths.reduce((n,p)=>n+(p.getAttribute('d').match(/M/g)||[]).length,0)
    const time = i*1001/24000
    el('timestamp').textContent = Math.floor(time/60)+':'+(time%60).toFixed(3).padStart(6,'0')
    el('digest').textContent = hex
    el('metrics').textContent = paths.length+' paths · '+fmt(count)+' contours · '+fmt(bytes.length)+' bytes'
    depth.max = paths.length
    depth.value = lastDepth
    art.setAttribute('aria-label','Drawing '+five(i))
    art.replaceChildren(svg)
    select.value=i
    el('prev').disabled = !select.selectedIndex
    el('next').disabled = select.selectedIndex === select.options.length-1
    position()
    show()
  } catch (e) {
    if (id!==requested) return
    if (proofFiles.samples[i]!==undefined) loaded.set(i,proofFiles.samples[i])
    else if (i===frame && raw) loaded.set(i,new TextDecoder().decode(raw))
    else loaded.delete(i)
    choices()
    notice(e.message)
  }
}
function step(amount) {
  const option = select.options[select.selectedIndex+amount]
  if (option) openFrame(+option.value)
}
function importFiles(list) {
  let first = null
  for (const file of list) {
    const match = /^(\d{5})\.svg$/.exec(file.name)
    if (!match || +match[1] >= proofFiles.hashes.length || file.size > 80000000) continue
    const n = +match[1]
    loaded.set(n,file)
    if (first===null) first=n
  }
  if (first===null) return notice('Select a numbered drawing such as 09100.svg.')
  choices()
  openFrame(first)
}
el('prev').onclick = ()=>step(-1)
el('next').onclick = ()=>step(1)
select.onchange = ()=>openFrame(+select.value)
ids.onchange = show
depth.oninput = show
el('blank').onclick = ()=>{ mode='full'; depth.value=0; show() }
el('tone').onclick = ()=>{ mode='full'; depth.value=paths.filter(p=>p.id.startsWith('tone-')).length; show() }
el('reset').onclick = ()=>{
  for (const p of paths) p.setAttribute('fill',original.get(p))
  depth.value=paths.length
  mode='full'
  magnify(1)
  show()
}
el('undo').onclick = ()=>{ selected().setAttribute('fill',original.get(selected())); show() }
el('color').oninput = ()=>{
  const current=selected()
  current.setAttribute('fill',el('color').value)
  if (+depth.value<=ids.selectedIndex) depth.value=ids.selectedIndex+1
  mode='full'
  show()
}
for (const b of document.querySelectorAll('[data-mode]')) b.onclick = ()=>{
  mode=b.dataset.mode
  if (+depth.value===0 && mode!=='one') depth.value=paths.length
  show()
}
for (const b of document.querySelectorAll('[data-zoom]')) b.onclick = ()=>magnify(+b.dataset.zoom)
art.addEventListener('pointerdown',event=>{
  if (event.button!==0) return
  drag={x:event.clientX,y:event.clientY,start:origin,target:event.target,pan:false}
  art.setPointerCapture(event.pointerId)
})
art.addEventListener('pointermove',event=>{
  if (!drag) return
  const dx=event.clientX-drag.x,dy=event.clientY-drag.y
  if (Math.hypot(dx,dy)>4) drag.pan=true
  if (!drag.pan || zoom===1) return
  origin=[drag.start[0]-dx*6144/(zoom*art.clientWidth),drag.start[1]-dy*2576/(zoom*art.clientHeight)]
  position()
})
art.addEventListener('pointerup',()=>{
  if (drag && !drag.pan && paths.includes(drag.target)) {
    ids.value=drag.target.id
    show()
  }
  drag=null
})
art.addEventListener('pointercancel',()=>{drag=null})
document.addEventListener('keydown',event=>{
  if (event.metaKey || event.altKey || event.ctrlKey || event.target.matches('input,select')) return
  if (event.key==='ArrowLeft' || event.key==='ArrowRight') {
    event.preventDefault()
    step(event.key==='ArrowLeft' ? -1 : 1)
  }
})
el('browse').onclick = ()=>el('import').click()
el('import').onchange = event=>{importFiles(event.target.files);event.target.value=''}
el('save').onclick = ()=>{
  if (!raw) return
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([raw],{type:'image/svg+xml'}))
  link.download=five(frame)+'.svg'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
choices()
openFrame(frame)

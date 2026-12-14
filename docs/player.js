import {media} from './media.js'

const $ = id => document.getElementById(id)
const all = selector => [...document.querySelectorAll(selector)]
const root = $('cinema'), player = $('player'), film = $('film')
const cover = $('cover'), toggle = $('toggle'), screen = $('screen')
const seek = $('seek'), bar = $('bar'), quality = $('quality'), options = $('choices')
const modal = $('downloads'), chapters = all('#chapters button')
const last = 11022, seconds = 1001 / 24000
const stamp = frame => (Math.min(last, Math.max(0,frame)) + .04) * seconds
const number = time => Math.min(last, Math.max(0, Math.floor(time / seconds + .00001)))
const clock = time => Math.floor(time / 60) + ':' + String(Math.floor(time) % 60).padStart(2,'0')
const bytes = n => n >= 1e9 ? (n / 1e9).toFixed(2) + ' GB' : Math.round(n / 1e6) + ' MB'
const icon = name => '<svg class="icon" aria-hidden="true"><use href="#' + name + '"/></svg>'
const label = (button,text,symbol,key) => {
  button.setAttribute('aria-label',text)
  button.title = text + (key ? ' (' + key + ')' : '')
  button.querySelector('use').setAttribute('href','#'+symbol)
}
let layout = 'landscape', selected = '4K', seeking = false, resume = false
let loading = false, didPlay = false, pointerStart = false, pending = null
let ticket = 0, hideTimer, messageTimer, spinTimer, animation
let playRequested = false, current = 0, previousVolume = 1
let tried = new Set(), preferSurround = false
const isFull = () => !!document.fullscreenElement || player.classList.contains('expanded')
function say(text) {
  clearTimeout(messageTimer)
  $('notice').textContent = text
  messageTimer = setTimeout(() => { $('notice').textContent = '' },3800)
}
function busy(value) {
  clearTimeout(spinTimer)
  if (!value) $('spinner').hidden = true
  else spinTimer = setTimeout(() => { if ($('error').hidden) $('spinner').hidden = false },450)
}
function wake() {
  player.classList.remove('idle')
  clearTimeout(hideTimer)
  if (isFull() && !film.paused) hideTimer=setTimeout(() => {
    if (options.hidden && !seeking && !film.paused && !$('controls').matches(':hover') && !$('controls').matches(':focus-visible')) player.classList.add('idle')
  },2600)
}
function paint(frame) {
  current = Math.min(Math.max(frame,0),last)
  $('time').textContent = film.ended && current === last ? '7:40' : clock(current * seconds)
  $('frame').textContent = String(current).padStart(5,'0')
  seek.value = current
  seek.setAttribute('aria-valuetext', $('time').textContent + ' of 7:40')
  bar.style.setProperty('--progress',(current / last * 100)+'%')
  const active = chapters.filter(b => +b.dataset.frame <= current).pop()
  for (const b of chapters) {
    if (didPlay && b === active) b.setAttribute('aria-current','true')
    else b.removeAttribute('aria-current')
  }
}
function transport() {
  const showPause = !film.paused || (loading && playRequested)
  const action = film.ended ? 'Replay' : showPause ? 'Pause' : 'Play'
  label(toggle,action,film.ended ? 'again' : showPause ? 'pause' : 'play','Space')
  screen.setAttribute('aria-label',action+' film')
}
function volumeChanged() {
  const off = film.muted || film.volume === 0
  if (film.volume > 0) previousVolume = film.volume
  label($('mute'),off ? 'Unmute' : 'Mute',off ? 'silent' : film.volume < .5 ? 'quiet' : 'sound','M')
  $('volume').value=off ? 0 : Math.round(film.volume*100)
}
// Web editions put stereo first. Local landscape masters put 5.1 first.
// Safari exposes both tracks. Other browsers keep their native selection.
function trackChoice() {
  const tracks=film.audioTracks
  const control=$('audioTrack')
  control.hidden=!tracks || tracks.length!==2
  if (control.hidden) return
  const stereoIndex=media[layout][selected].surroundFirst ? 1 : 0
  const index=preferSurround ? 1-stereoIndex : stereoIndex
  tracks[1-index].enabled=false
  tracks[index].enabled=true
  control.textContent=preferSurround ? '5.1' : 'Stereo'
  control.setAttribute('aria-label',preferSurround ? 'Switch to stereo' : 'Switch to surround sound')
  control.title=control.getAttribute('aria-label')
}
$('audioTrack').onclick=()=>{preferSurround=!preferSurround; trackChoice()}
// WebKit may expose an empty list at loadedmetadata, then attach both AAC tracks.
film.audioTracks?.addEventListener('addtrack',trackChoice)
film.audioTracks?.addEventListener('removetrack',trackChoice)
function mute() {
  if (film.volume===0) { film.volume=previousVolume; film.muted=false }
  else film.muted=!film.muted
  volumeChanged()
}
function clockLoop() {
  if (film.paused || film.ended) return
  if (!seeking && pending===null && !film.seeking && !('requestVideoFrameCallback' in film)) {
    const i=number(film.currentTime)
    if (i!==current) paint(i)
  }
  animation = requestAnimationFrame(clockLoop)
}
function presented(_,meta) {
  if (!seeking && pending===null && !film.seeking && !film.paused) paint(number(meta.mediaTime))
  film.requestVideoFrameCallback(presented)
}
function menus() {
  root.dataset.layout=layout
  for (const b of all('[data-mode]')) b.setAttribute('aria-pressed',String(b.dataset.mode===layout))
  quality.firstElementChild.textContent=selected
  quality.setAttribute('aria-label','Playback quality, '+selected)
  options.replaceChildren()
  for (const [name,item] of Object.entries(media[layout])) {
    if (item.fileOnly) continue
    const b=document.createElement('button')
    b.type='button'
    b.setAttribute('aria-pressed',String(selected===name))
    b.setAttribute('aria-label',name+' '+item.codec)
    b.innerHTML=name+'<span>'+item.codec+'</span>'+(selected===name ? icon('check') : '')
    b.onclick=() => { closeOptions(true); if (selected!==name) change(layout,name) }
    options.append(b)
  }
}
function closeOptions(refocus=false) {
  options.hidden=true
  quality.setAttribute('aria-expanded','false')
  if (refocus) quality.focus({preventScroll:true})
}
function showOptions() {
  if (!options.hidden) return closeOptions(true)
  options.hidden=false
  quality.setAttribute('aria-expanded','true')
  options.querySelector('[aria-pressed=true]').focus({preventScroll:true})
}
function failed() {
  if (!$('error').hidden || !film.getAttribute('src')) return
  tried.add(layout+selected)
  const next=['4K','HD'].find(size=>media[layout][size] && !tried.has(layout+size))
  if (next) {
    const earlier=selected
    selected=next
    menus()
    say(earlier+' playback is unavailable here. Switched to '+next+'.')
    load(current,playRequested)
    return
  }
  playRequested=false; loading=false
  film.pause(); busy(false)
  $('message').textContent='The film couldn’t load. Check the connection or save the MP4.'
  $('error').hidden=false
  transport()
}
function start() {
  playRequested=true
  const id=ticket
  const attempt=film.play()
  if (attempt) attempt.catch(e => {
    if (id!==ticket || e.name==='AbortError') return
    if (e.name==='NotAllowedError') {
      playRequested=false; busy(false); transport(); say('Press play to start the film.')
    } else if (film.error || e.name==='NotSupportedError') failed()
    else { busy(false); say('Playback paused. Press play to resume.') }
  })
}
function load(frame,play) {
  ticket++
  $('error').hidden=true
  film.pause()
  pending=frame
  playRequested=play
  loading=true
  cover.hidden=false
  busy(true)
  paint(frame)
  $('buffered').style.width='0'
  film.preload='auto'
  $('audioTrack').hidden=true
  film.src=media[layout][selected].url
  film.load()
  if (play) start()
  transport()
}
function change(mode,size) {
  if (!media[mode][size]) size='4K'
  const active=film.hasAttribute('src')
  const playing=(!film.paused || playRequested) && !film.ended
  layout=mode; selected=size
  tried.clear(); menus()
  if (active) load(current,playing)
}
function playPause() {
  if (!film.hasAttribute('src') || film.error || !$('error').hidden) {
    tried.clear(); load(current,true); return
  }
  if (!film.paused || (loading && playRequested)) {
    playRequested=false; film.pause(); busy(false); transport()
  } else {
    if (film.ended || current===last) jump(0,false)
    start()
  }
}
function jump(frame,play) {
  frame=Math.min(last,Math.max(0,Math.round(frame)))
  if (!film.hasAttribute('src') || film.error) { tried.clear(); load(frame,play); return }
  if (!play) { playRequested=false; film.pause() }
  paint(frame)
  if (!film.readyState) pending=frame
  else { pending=null; film.currentTime=stamp(frame); busy(true) }
  if (play) start()
  transport()
}
function finishLoad() {
  if (film.readyState<2 || pending!==null || film.seeking || film.error) return
  loading=false; cover.hidden=true; busy(false); transport()
}
function progress() {
  if (!film.duration) return
  for (let i=0;i<film.buffered.length;i++) {
    if (film.buffered.start(i)<=film.currentTime && film.buffered.end(i)>=film.currentTime) {
      $('buffered').style.width=(100*film.buffered.end(i)/film.duration)+'%'; return
    }
  }
  $('buffered').style.width='0'
}
film.addEventListener('loadedmetadata',() => {
  trackChoice()
  if (pending!==null) {
    const frame=pending
    pending=null
    if (frame!==0) film.currentTime=stamp(frame)
  }
})
film.addEventListener('playing',() => {
  didPlay=true; playRequested=true; finishLoad(); wake()
  cancelAnimationFrame(animation)
  if (!('requestVideoFrameCallback' in film)) clockLoop()
})
film.addEventListener('play',transport)
film.addEventListener('pause',() => {
  if (!loading) playRequested=false
  transport(); wake()
})
film.addEventListener('ended',() => { playRequested=false; paint(last); transport(); wake() })
film.addEventListener('error',failed)
film.addEventListener('progress',progress)
film.addEventListener('waiting',() => busy(true))
film.addEventListener('seeking',() => busy(true))
film.addEventListener('seeked',() => {
  finishLoad()
  if (!seeking && pending===null) paint(number(film.currentTime))
  progress()
})
film.addEventListener('loadeddata',()=>{trackChoice();finishLoad()})
film.addEventListener('canplay',finishLoad)
film.addEventListener('volumechange',volumeChanged)
if ('requestVideoFrameCallback' in film) film.requestVideoFrameCallback(presented)
for (const b of chapters) {
  const n=+b.dataset.frame
  if (n>0) {
    const tick=document.createElement('i')
    tick.style.left=n/last*100+'%'
    $('markers').append(tick)
  }
  b.onclick=()=>jump(n,true)
}
function seekStart() {
  if (seeking) return
  seeking=true
  resume=!film.paused || playRequested
  film.pause()
}
function seekEnd() {
  if (!seeking) return
  seeking=false
  jump(+seek.value,resume)
  $('hoverTime').hidden=true
}
seek.addEventListener('pointerdown',e=>{pointerStart=true; seekStart(); seek.setPointerCapture(e.pointerId)})
seek.addEventListener('input',()=>{ seekStart(); paint(+seek.value) })
seek.addEventListener('change',()=>{if (!pointerStart) seekEnd()})
seek.addEventListener('lostpointercapture',()=>{pointerStart=false;seekEnd()})
seek.addEventListener('pointermove',e=>{
  const rect=bar.getBoundingClientRect()
  const dx=Math.min(rect.width,Math.max(0,e.clientX-rect.left))
  const tooltip=$('hoverTime')
  tooltip.hidden=false
  tooltip.textContent=clock(dx/rect.width*last*seconds)
  tooltip.style.left=Math.max(26,Math.min(rect.width-26,dx))+'px'
})
seek.addEventListener('pointerleave',()=>{$('hoverTime').hidden=true})
$('volume').oninput=()=>{film.volume=+$('volume').value/100;film.muted=film.volume===0}
$('mute').onclick=mute
toggle.onclick=screen.onclick=playPause
$('retry').onclick=()=>{tried.clear();load(current,true)}
quality.onclick=showOptions
document.addEventListener('pointerdown',e=>{if (!e.target.closest('.quality')) closeOptions()})
document.addEventListener('focusin',e=>{if (!e.target.closest('.quality')) closeOptions()})
for (const b of all('[data-mode]')) b.onclick=()=>{if (layout!==b.dataset.mode) change(b.dataset.mode,selected)}
function downloadList(mode) {
  for (const b of all('[data-edition]')) b.setAttribute('aria-pressed',String(b.dataset.edition===mode))
  $('editions').replaceChildren()
  for (const [title,data] of Object.entries(media[mode])) {
    if (title==='HD') continue
    const link=document.createElement('a')
    link.href=data.download || data.url
    if (data.local) { link.target='_blank'; link.rel='noopener' }
    else link.download='Free Bird - '+title+' '+mode+'.mp4'
    link.setAttribute('aria-label',(data.local?'Open ':'Download ')+title+' '+mode+' MP4, '+bytes(data.bytes))
    link.innerHTML='<strong>'+title+'</strong><small>'+data.width+' × '+data.height+'<br>'+data.codec+'</small><small>'+bytes(data.bytes)+'</small>'+icon(data.local?'out':'download')
    $('editions').append(link)
  }
  $('formatNote').textContent=mode==='portrait' ? 'The full frame sits on a dark 9:16 background.' : 'Choose 4K for broad compatibility. 8K requires HEVC playback.'
}
let resumeAfterModal=false
function openDownloads() {
  closeOptions()
  resumeAfterModal=!film.paused
  if (resumeAfterModal) {playRequested=false;film.pause()}
  downloadList(layout)
  modal.showModal()
}
$('get').onclick=$('files').onclick=openDownloads
$('dismiss').onclick=()=>modal.close()
modal.addEventListener('click',e=>{if (e.target===modal) {
  const r=modal.getBoundingClientRect()
  if (e.clientX<r.left || e.clientY<r.top || e.clientX>r.right || e.clientY>r.bottom) modal.close()
}})
modal.addEventListener('close',()=>{if (resumeAfterModal) start(); resumeAfterModal=false})
for (const b of all('[data-edition]')) b.onclick=()=>downloadList(b.dataset.edition)
function fullChanged() {
  const active=isFull()
  label($('full'),active?'Exit full screen':'Full screen',active?'shrink':'expand','F')
  wake()
}
async function fullscreen() {
  closeOptions()
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else if (player.classList.contains('expanded')) player.classList.remove('expanded')
    else if (player.requestFullscreen) await player.requestFullscreen()
    else if (film.webkitEnterFullscreen && film.readyState) film.webkitEnterFullscreen()
    else player.classList.add('expanded')
  } catch { player.classList.toggle('expanded') }
  fullChanged()
}
document.addEventListener('fullscreenchange',fullChanged)
$('full').onclick=fullscreen
for (const evt of ['pointermove','pointerdown','keydown','focusin']) player.addEventListener(evt,wake)
document.addEventListener('keydown',e=>{
  if (modal.open || e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return
  const key=e.key.toLowerCase()
  if (key==='escape') {
    if (!options.hidden) closeOptions(true)
    else if (player.classList.contains('expanded')) fullscreen()
    return
  }
  if (e.target.matches('input') || (e.target.closest('button,a') && [' ','enter'].includes(key))) return
  if (key===' ' || key==='k') playPause()
  else if (key==='m') mute()
  else if (key==='f') fullscreen()
  else if (key==='arrowright' || key==='arrowleft') jump(current+(key==='arrowright'?1:-1)*(e.shiftKey?24:120),!film.paused)
  else if (key===',' || key==='.') jump(current+(key==='.'?1:-1),false)
  else if (/^[1-4]$/.test(key)) jump(+chapters[Number(key)-1].dataset.frame,true)
  else if (key==='home' || key==='end') jump(key==='home'?0:last,false)
  else return
  e.preventDefault(); wake()
})
menus(); volumeChanged(); paint(0)

// Calendar positions belong to the loaded release. Only the browse row supplies a record link.
const monthNames = 'January February March April May June July August September October November December'.split(' ')
const weekdays = 'Sunday Monday Tuesday Wednesday Thursday Friday Saturday'.split(' ')
const monthOf = iso => Number(iso.slice(0,4))*12 + Number(iso.slice(5,7)) - 1
const year = m => Math.floor(m/12)
const pad = n => String(n).padStart(2,'0')
const monthKey = m => String(year(m)).padStart(4,'0')+'-'+pad(m%12+1)
const monthLabel = m => monthNames[m%12]+' '+year(m)
const dayOfWeek = iso => new Date(iso+'T00:00:00Z').getUTCDay()
const longDate = iso => weekdays[dayOfWeek(iso)]+', '+Number(iso.slice(-2))+' '+monthLabel(monthOf(iso))
const count = n => n.toLocaleString('en-US')
const many = n => count(n)+(n===1?' record':' records')
const clamp = (n,min,max) => Math.max(min,Math.min(max,n))
const dateButton = '[data-day],[data-date]'
const dateFor = button => button.dataset.day||button.dataset.date

export function calendarSelection(index,keys,allowed=null){
 const dates=new Map(), totals=new Map()
 const selected=new Set(keys)
 const includes=(key,number)=>selected.has(key)&&(!allowed||allowed.has(number))
 function addDates(entries,length){
  for(const [date,group,number] of entries){
   const key=index.groups[group]
   if(!includes(key,number))continue
   const digits=String(date).padStart(length,'0')
   const ym=digits.slice(0,4)+'-'+digits.slice(4,6)
   const slot=length===8?ym+'-'+digits.slice(6):ym
   const month=monthOf(ym)
   if(!dates.has(slot))dates.set(slot,[])
   dates.get(slot).push({key,number})
   if(!totals.has(month))totals.set(month,{count:0,groups:new Map()})
   const item=totals.get(month)
   item.count++
   item.groups.set(key,(item.groups.get(key)||0)+1)
  }
 }
 addDates(index.days,8)
 addDates(index.monthOnly||[],6)
 // Month-only records follow the known days in their month.
 const order=[...dates].sort(([a],[b])=>a.padEnd(10,'9').localeCompare(b.padEnd(10,'9')))
  .flatMap(([,records])=>records.map(r=>r.number))
 const dated=order.length
 const other=(index.otherDates||[]).map(([group,number])=>({key:index.groups[group],number}))
  .filter(({key,number})=>includes(key,number))
 if(other.length){
  dates.set('other',other)
  for(const {number} of other)order.push(number)
 }
 const months=[...totals.keys()].sort((a,b)=>a-b)
 // Start where the most collections overlap, then prefer busier months.
 const best=months.reduce((a,b)=>{
  const x=totals.get(a),y=totals.get(b)
  return y.groups.size>x.groups.size||y.groups.size===x.groups.size&&y.count>x.count?b:a
 },months[0])
 return {dates,totals,order,dated,other:other.length,months,lo:months[0],hi:months.at(-1),best}
}

const color = key => ['diplodocus','douglass','carnegie'].includes(key)?key:'otherCollection'

function grid(m,dates,labels,current,mini=false){
 const start=dayOfWeek(monthKey(m)+'-01')
 const total=new Date(Date.parse(monthKey(m+1)+'-01T00:00:00Z')-1).getUTCDate()
 let html=weekdays.map(d=>`<span class="dayName">${d.slice(0,mini?1:3)}</span>`).join('')
 for(let n=0;n<start;n++)html+='<span aria-hidden="true"></span>'
 for(let n=1;n<=total;n++){
  const iso=monthKey(m)+'-'+pad(n), list=dates.get(iso)
  const marker=current===iso?' aria-current="date"':''
  if(!list){html+=`<span class="emptyDate"${marker}>${n}</span>`;continue}
  const size=list.length
  const unique=[...new Set(list.map(r=>r.key))]
  const label=longDate(iso)+', '+many(size)+', '+unique.map(k=>labels[k]).join(', ')
  // On busy days reserve a stripe for each collection. Paging covers every record.
  const heads=unique.map(k=>list.find(r=>r.key===k))
  const bands=size<=3?list:heads.concat(list.filter(r=>!heads.includes(r))).slice(0,3)
  const stripes=bands.map(r=>`<b class="${color(r.key)}" data-index="${list.indexOf(r)}"></b>`).join('')
  html+=`<button type="button" class="letterDate${size>1?' plural':''}${size>2?' crowded':''}" data-day="${iso}"
     aria-label="${label}"${marker} aria-controls="letterPop">
    <span class="bands" aria-hidden="true">${stripes}</span><span class="num">${n}</span>
    ${size>2&&!mini?`<span class="multiplicity">${size}</span>`:''}</button>`
 }
 return `<div class="dateGrid">${html}</div>`
}

function monthRecords(m,dates,current){
 const key=monthKey(m), records=dates.get(key)
 if(!records?.length)return ''
 return `<button type="button" class="monthRecords" data-date="${key}" aria-controls="letterPop"${current===key?' aria-current="date"':''}>Day unknown · ${many(records.length)}</button>`
}

function arrow(icon,code,delta,what,disabled=false){
 return `<button type="button" data-${code}="${delta}" class="dateArrow" aria-label="${delta<0?'Previous':'Next'} ${what}"${disabled?' disabled':''}>${icon(delta<0?'prev':'next')}</button>`
}

// The shared GoatCounter adapter handles opt-outs, event names and network requests.
// Keep its work out of the current render, including when a preview opens a letter.
export function calendarUsage(analytics){
 if(!analytics?.event){
  const skip=()=>{}
  return {screen:skip,action:skip,preview:skip,cancelPreview:skip,confirmPreview:skip}
 }
 let visible=false,usedMini=false,pending,hoverTimer
 const moves={}
 function send(name,delay=0){
  return setTimeout(()=>analytics.event('correspondence-calendar-'+name),delay)
 }
 function action(source,name){
  if(source==='mini'&&!usedMini){
   usedMini=true
   send('mini-use')
  }
  const key=source==='mini'?'mini-'+name:name
  if(name==='month'){
   clearTimeout(moves[source])
   moves[source]=send(key,350)
  }else send(key)
 }
 function screen(view,source){
  if(view==='calendar'&&!visible)send('view')
  visible=view==='calendar'
  if(view==='reader'){
   if(source==='full'||source==='mini')action(source,'letter-open')
   usedMini=false
  }
 }
 function cancelPreview(){
  if(!pending)return
  clearTimeout(hoverTimer)
  pending=null
 }
 function confirmPreview(){
  if(pending)action(pending,'preview')
  cancelPreview()
 }
 function preview(source,explicit){
  cancelPreview()
  pending=source
  if(explicit)confirmPreview()
  else hoverTimer=setTimeout(confirmPreview,400)
 }
 return {screen,action,preview,cancelPreview,confirmPreview}
}

// Both calendars share one popover and one in-flight selection. Never show the
// response from a previous date after a hover, month change or reader navigation.
function previews(popup,icon,load,usage){
 let trigger=null,pinned=false,hoverTimer,closeTimer,revision=0,position=0,items
 function dismiss(restore=false){
  usage.cancelPreview()
  clearTimeout(hoverTimer)
  clearTimeout(closeTimer)
  revision++
  const previous=trigger
  previous?.classList.remove('viewing')
  trigger=null
  pinned=false
  popup.hidden=true
  popup.replaceChildren()
  if(restore&&previous?.isConnected)previous.focus({preventScroll:true})
 }
 function later(){
  clearTimeout(closeTimer)
  if(!pinned)closeTimer=setTimeout(()=>dismiss(),300)
 }
 function align(){
  if(!trigger?.isConnected)return dismiss()
  const rect=trigger.getBoundingClientRect()
  const w=popup.offsetWidth,h=popup.offsetHeight
  const width=document.documentElement.clientWidth,height=window.innerHeight
  const x=rect.left+rect.width/2,y=rect.top+rect.height/2
  let side,left,top
  if(width>=650&&(width-rect.right>w+17||rect.left>w+17)){
   side=width-rect.right>w+17?'left':'right'
   left=side==='left'?rect.right+8:rect.left-w-8
   top=clamp(y-h/2,8,height-h-8)
  }else{
   left=clamp(x-w/2,8,width-w-8)
   side=height-rect.bottom>h+16||height-y>y?'top':'bottom'
   top=clamp(side==='top'?rect.bottom+8:rect.top-h-8,8,height-h-8)
  }
  popup.style.left=left+'px'
  popup.style.top=top+'px'
  popup.dataset.side=side
  popup.style.setProperty('--pin-x',clamp(x-left,15,w-15)+'px')
  popup.style.setProperty('--pin-y',clamp(y-top,14,h-14)+'px')
 }
 async function show(button,list,i,lock,focus=false){
  dismiss()
  if(!button.isConnected)return
  const ticket=revision,date=dateFor(button)
  trigger=button
  pinned=lock
  items=list
  position=(i+list.length)%list.length
  button.classList.add('viewing')
  const size=list.length
  const pageLabel=date.length===10?'record on this day':'record in this group'
  const footer=size<2?'':`<div class="popFoot"><span>${many(size)}</span><div class="pageLetters">
   ${arrow(icon,'poppage',-1,pageLabel)}<span>${position+1} of ${size}</span>${arrow(icon,'poppage',1,pageLabel)}</div></div>`
  const heading=date==='other'?'<span>Other dates</span>':
   `<time datetime="${date}">${date.length===7?monthLabel(monthOf(date))+' · day unknown':longDate(date)}</time>`
  popup.innerHTML=`<div class="popHead">${heading}
   <button type="button" aria-label="Close preview" class="closePop">${icon('close')}</button></div>
   <div class="popBody" aria-live="polite"><p class="popStatus">Loading preview…</p></div>${footer}`
  const box=popup.querySelector('.popBody')
  popup.hidden=false
  align()
  try{
   const {html,onOpen}=await load(list[position],date)
   if(ticket!==revision)return
   box.innerHTML=html
   const link=box.querySelector('.letterLink')
   const source=button.closest('.miniCalendar')?'mini':'full'
   link.dataset.calendarSource=source
   usage.preview(source,pinned)
   // The reader confirms same-tab opens after it renders. A new tab has
   // its own reader, so attribute that request here without changing its URL.
   link.onclick=e=>{
    if(e.altKey||e.defaultPrevented)return
    usage.confirmPreview()
    if(e.ctrlKey||e.metaKey||e.shiftKey)usage.action(source,'letter-open')
    onOpen()
   }
   link.onauxclick=e=>{
    if(e.button!==1||e.altKey||e.defaultPrevented)return
    usage.confirmPreview()
    usage.action(source,'letter-open')
   }
  }catch{
   if(ticket!==revision)return
   box.innerHTML='<p class="popStatus">Preview unavailable. <button class="retry">Retry</button></p>'
  }
  align()
  if(focus)box.querySelector('a,button')?.focus({preventScroll:true})
 }
 function attach(el,dates,currentNumber){
  function indexAt(b,e){
   const list=dates.get(dateFor(b))
   if(list.length===1)return 0
   if(e.detail||e.type.startsWith('pointer')){
    for(const stripe of b.querySelectorAll('.bands b')){
     const box=stripe.getBoundingClientRect()
     if(box.top<=e.clientY&&e.clientY<=box.bottom)return Number(stripe.dataset.index)
    }
   }
   return Math.max(0,list.findIndex(r=>r.number===currentNumber))
  }
  el.addEventListener('pointerover',e=>{
   const b=e.target.closest(dateButton)
   if(!b||e.buttons||e.pointerType!=='mouse'||b.contains(e.relatedTarget))return
   clearTimeout(hoverTimer)
   if(trigger===b){clearTimeout(closeTimer);return}
   if(pinned)return
   // Keep the preview reachable when the pointer crosses a neighboring day.
   const list=dates.get(dateFor(b))
   hoverTimer=setTimeout(()=>show(b,list,indexAt(b,e),false),100)
  })
  el.addEventListener('pointermove',e=>{
   if(e.buttons||pinned||!trigger||e.pointerType!=='mouse'||!trigger.contains(e.target))return
   const i=indexAt(trigger,e)
   if(i!==position)show(trigger,items,i,false)
  })
  el.addEventListener('pointerout',e=>{
   const b=e.target.closest(dateButton)
   if(!b||b.contains(e.relatedTarget))return
   clearTimeout(hoverTimer)
   if(b===trigger)later()
  })
  el.addEventListener('click',e=>{
   const b=e.target.closest(dateButton)
   if(!b||e.defaultPrevented)return
   const i=indexAt(b,e)
   if(trigger===b&&position===i){
    if(pinned)return dismiss()
    const link=popup.querySelector('.letterLink')
    if(link){
     pinned=true
     clearTimeout(closeTimer)
     usage.confirmPreview()
     if(!e.detail)link.focus({preventScroll:true})
     return
    }
   }
   show(b,dates.get(dateFor(b)),i,true,!e.detail)
  })
 }
 popup.addEventListener('pointerenter',()=>{clearTimeout(hoverTimer);clearTimeout(closeTimer)})
 popup.addEventListener('pointerleave',later)
 popup.addEventListener('focusin',()=>pinned=true)
 popup.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b||!trigger)return
  if(b.matches('.closePop'))dismiss(true)
  else show(trigger,items,position+Number(b.dataset.poppage||0),true,!e.detail)
 })
 document.addEventListener('keydown',e=>{
  if(!trigger)return
  if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();dismiss(true)}
  else if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
   e.preventDefault();e.stopImmediatePropagation()
   if(items.length>1)show(trigger,items,position+(e.key==='ArrowRight'?1:-1),true,true)
  }
 },true)
 for(const name of ['pointerdown','focusin'])document.addEventListener(name,e=>{
  if(trigger&&!popup.contains(e.target)&&!trigger.contains(e.target))dismiss()
 },true)
 document.addEventListener('scroll',e=>{
  if(trigger&&(e.target===document||e.target.contains(trigger)))dismiss()
 },true)
 window.addEventListener('resize',()=>dismiss())
 return {attach,dismiss}
}

// Aggregate only month totals when resizing. Moving the handle never reads a record.
function timeline(root,{lo,hi,totals},keys){
 const box=root.querySelector('.rangeBox'),range=hi-lo+1
 const n=Math.min(range,Math.max(16,Math.floor(box.clientWidth/6)))
 const bins=Array.from({length:n},()=>keys.map(()=>0))
 for(const [month,item] of totals){
  const bin=bins[Math.floor((month-lo)*n/range)]
  keys.forEach((key,i)=>bin[i]+=item.groups.get(key)||0)
 }
 const total=bin=>bin.reduce((a,b)=>a+b,0)
 const max=Math.max(1,...bins.map(total))
 box.querySelector('.chart').replaceChildren(...bins.map(bin=>{
  const bar=document.createElement('div')
  bar.style.height=100*Math.sqrt(total(bin)/max)+'%'
  bin.forEach((v,i)=>{
   if(!v)return
   const part=document.createElement('b')
   part.className=color(keys[i])
   part.style.flex=String(v)
   bar.append(part)
  })
  return bar
 }))
 const labels=[year(lo)],gap=Math.max(42,box.clientWidth/13)
 let last=0
 for(let y=year(lo)+1;y<year(hi);y++){
  const x=(y*12-lo)*box.clientWidth/range
  if(y%10===0&&box.clientWidth-x>gap&&x-last>gap){labels.push(y);last=x}
 }
 if(year(lo)!==year(hi))labels.push(year(hi))
 box.querySelector('.axis').replaceChildren(...labels.map((y,i)=>{
  const tick=document.createElement('span')
  tick.style.left=(!i?0:i===labels.length-1?100:(y*12-lo)*100/range)+'%'
  tick.textContent=y
  return tick
 }))
}

function panorama(root,data,requested,preview,options){
 const {groups,labels,filterChips,hasFilters,highlight,icon,esc,onFilter,onMonth,usage}=options
 const {lo,hi,dates,months,totals,dated,other}=data
 const keys=Object.keys(groups)
 const tabs=['',...keys].map(k=>{
  const active=k?data.keys.includes(k)&&data.keys.length<keys.length:data.keys.length===keys.length
  const label=k?`<span class="dot ${color(k)}"></span>${labels[k]}`:'All collections'
  return `<button data-filter="${esc(k)}" aria-pressed="${active}">${label}</button>`
 }).join('')
 const coverage=dated?`${count(dated)} dated ${dated===1?'record':'records'} <b>·</b> ${year(lo)}${year(lo)===year(hi)?'':'–'+year(hi)}`:
  other?'The matching records are listed under Other dates':'No records match these filters'
 root.innerHTML=`<div class="calBanner"><div class="calWrap">
   <div class="calHeading">
    <div class="calTitle"><h1 tabindex="-1">Correspondence calendar</h1><span class="coverage">${coverage}</span></div>
    ${filterChips||hasFilters?`<div class="chips calendarFilters" role="group" aria-label="Active filters">${filterChips}
     ${hasFilters?'<button type="button" class="link clearCalendarFilters" data-act="clear-calendar-filters">Clear all filters</button>':''}
    </div>`:''}
   </div>
   <div class="calActions" ${dated?'':'hidden'}>
    <label class="dateJump">${icon('date')}<span>Jump to month</span>${icon('down')}
     <select aria-label="Jump to month"><option value="">Jump to month</option>
     ${months.map(m=>`<option value="${m}">${monthLabel(m)} · ${many(totals.get(m).count)}</option>`).join('')}</select>
    </label>
    <div class="turn">${arrow(icon,'step',-1,'month')}${arrow(icon,'step',1,'month')}</div>
   </div>
  </div></div>
  <nav class="ctabs" aria-label="Calendar collections"><div class="calWrap">${tabs}</div></nav>
  <div class="calWrap calBody" ${dated?'':'hidden'}>
   <div class="months" role="region" aria-label="Scrollable calendar"><div class="monthsInner"></div></div>
   <div class="rangeBox">
    <div class="chart" aria-hidden="true"></div><div class="thumb"></div><div class="axis" aria-hidden="true"></div>
    <input type="range" step="1" aria-label="Move through the calendar">
   </div>
   <div class="calFoot"><span>Drag to browse months. Hover or tap a colored date to preview its records.</span><button type="button" class="nextActive" disabled></button></div>
   <div class="visuallyQuiet" role="status"></div>
  </div>
  ${other?`<div class="calWrap otherDateRecords"><button type="button" class="monthRecords" data-date="other" aria-controls="letterPop"${highlight==='other'?' aria-current="true"':''}>Other dates · ${many(other)}</button></div>`:''}`
 const q=selector=>root.querySelector(selector)
 q('.ctabs').onclick=e=>{
  const b=e.target.closest('button')
  if(!b||b.getAttribute('aria-pressed')==='true')return
  const key=b.dataset.filter
  if(key&&!keys.includes(key))return
  usage.action('full','collection-'+(key||'all'))
  onFilter(key)
 }
 if(other)preview.attach(q('.otherDateRecords'),dates)
 if(!dated)return
 const strip=q('.months'),rail=q('.monthsInner'),scrub=q('.rangeBox input'),select=q('.dateJump select')
 let first=requested?monthOf(requested):data.best
 let span=1,pitch=0,drag,frame
 const slots=new Map()
 const max=()=>hi-span+1
 const monthTitle=()=>span===1?monthLabel(first):monthLabel(first)+' – '+monthLabel(first+span-1)
 // A full-width track preserves native horizontal scrolling. Only the visible
 // months and two neighbors on either side have DOM nodes or focus targets.
 function draw(moved=false){
  const left=Math.max(lo,first-2),end=first+span-1,right=Math.min(hi,end+2)
  for(const [m,el] of slots)if(m<left||m>right){el.remove();slots.delete(m)}
  let previous=null
  for(let m=left;m<=right;m++){
   let el=slots.get(m)
   if(!el){
    el=document.createElement('section')
    el.className='monthSlot'
    el.innerHTML=`<div class="monthHeading"><h2>${monthNames[m%12]} <span>${year(m)}</span></h2>
      <span>${many(totals.get(m)?.count||0)}</span></div>${grid(m,dates,labels,highlight)}
      <div class="monthExtras">${monthRecords(m,dates,highlight)}</div>`
    if(previous)previous.after(el)
    else rail.prepend(el)
    slots.set(m,el)
   }
   el.inert=m<first||m>end
   previous=el
  }
  rail.style.paddingLeft=(left-lo)*pitch+'px'
  q('[data-step="-1"]').disabled=first<=lo
  q('[data-step="1"]').disabled=first>=max()
  select.value=totals.has(first)?String(first):''
  const jump=q('.nextActive')
  jump.disabled=months.some(m=>m>=first&&m<=end)
  if(!jump.disabled){
   const target=months.find(m=>m>end)??hi
   jump.innerHTML='Next records · '+monthLabel(target)+' '+icon('next')
   jump.onclick=()=>seek(target)
  }
  scrub.value=first
  scrub.setAttribute('aria-valuetext',monthTitle())
  const x=(first-lo+span/2)/(hi-lo+1)
  q('.thumb').style.left='clamp(7px,'+(x*100)+'%,calc(100% - 7px))'
  onMonth(monthKey(first))
  if(moved)usage.action('full','month')
 }
 function resize(){
  const width=strip.getBoundingClientRect().width
  if(!width)return
  span=Math.min(width>=1020?3:width>=672?2:1,hi-lo+1)
  pitch=Math.floor(width/span*64)/64
  first=clamp(first,lo,max())
  rail.style.setProperty('--slot',pitch+'px')
  rail.style.width=(hi-lo+1)*pitch+'px'
  scrub.min=lo
  scrub.max=max()
  draw()
  strip.scrollLeft=(first-lo)*pitch
  timeline(root,data,keys)
 }
 function seek(m,smooth=false){
  preview.dismiss()
  const target=clamp(m,lo,max())
  const animate=smooth&&Math.abs(target-first)===1&&!matchMedia('(prefers-reduced-motion: reduce)').matches
  if(!animate&&target!==first){first=target;draw(true)}
  strip.scrollTo({left:(target-lo)*pitch,behavior:animate?'smooth':'instant'})
 }
 const observer=new ResizeObserver(resize)
 observer.observe(strip)
 resize()
 function onScroll(){
  const m=clamp(lo+Math.round(strip.scrollLeft/pitch),lo,max())
  if(first!==m){first=m;draw(true)}
 }
 strip.onscroll=()=>{
  if(!strip.clientWidth||!pitch)return
  preview.dismiss()
  cancelAnimationFrame(frame)
  frame=requestAnimationFrame(onScroll)
 }
 strip.onscrollend=()=>{q('.visuallyQuiet').textContent=monthTitle()}
 strip.onpointerdown=e=>{
  if(e.pointerType==='mouse'&&e.button===0)drag={x:e.clientX,left:strip.scrollLeft}
 }
 strip.onpointermove=e=>{
  if(!drag||!e.buttons)return
  const delta=e.clientX-drag.x
  if(Math.abs(delta)>5&&!drag.on){
   drag.on=true
   strip.setPointerCapture(e.pointerId)
   strip.classList.add('dragging')
   preview.dismiss()
  }
  if(drag.on)strip.scrollLeft=drag.left-delta
 }
 strip.onpointerup=strip.onpointercancel=strip.onlostpointercapture=()=>{
  if(drag?.on){
   const target=lo+Math.round(strip.scrollLeft/pitch)
   strip.classList.remove('dragging')
   seek(target,true)
  }
  drag=null
 }
 preview.attach(strip,dates)
 for(const b of root.querySelectorAll('[data-step]'))b.onclick=()=>seek(first+Number(b.dataset.step),true)
 select.onchange=()=>{if(select.value)seek(Number(select.value))}
 scrub.oninput=()=>seek(Number(scrub.value))
 root.onkeydown=e=>{
  if(e.target.matches('input,select')||!['ArrowLeft','ArrowRight'].includes(e.key))return
  e.preventDefault()
  seek(first+(e.key==='ArrowLeft'?-1:1),true)
 }
 return ()=>{
  observer.disconnect()
  cancelAnimationFrame(frame)
  root.onkeydown=null
 }
}

export function createCalendar(index,options){
 const {root,popup,groups,esc,icon,load,onExpand}=options
 const labels=Object.fromEntries(Object.entries(groups).map(([k,label])=>[k,esc(label)]))
 const usage=calendarUsage(options.analytics)
 const preview=previews(popup,icon,load,usage)
 let selected,dispose
 function selection(keys,allowed){
  if(!selected||selected.allowed!==allowed||selected.keys.length!==keys.length||keys.some((k,i)=>selected.keys[i]!==k)){
   selected={...calendarSelection(index,keys,allowed),keys:keys.slice(),allowed}
  }
  return selected
 }
 function close(){
  preview.dismiss()
  dispose?.()
  dispose=null
  root.replaceChildren()
 }
 function open(keys,month,allowed,{filterChips='',hasFilters=Boolean(filterChips),highlight}={}){
  close()
  dispose=panorama(root,selection(keys,allowed),month,preview,{...options,labels,usage,filterChips,hasFilters,highlight})
 }
 function mini(el,number,date,keys,allowed){
  const data=selection(keys,allowed)
  let current=monthOf(date)
  // The reader's date can fall outside the current calendar selection.
  const lo=Math.min(current,data.lo??current),hi=Math.max(current,data.hi??current)
  const {dates}=data
  function move(delta){
   preview.dismiss()
   const target=clamp(current+delta,lo,hi)
   if(target!==current)usage.action('mini','month')
   current=target
   const month=monthLabel(current)
   const focus=el.contains(document.activeElement)
   el.innerHTML=`<div class="miniHead">
    ${arrow(icon,'mstep',-1,'month',current===lo)}
    <button type="button" data-expand aria-label="Open full calendar at ${month}">${month}${icon('open')}</button>
    ${arrow(icon,'mstep',1,'month',current===hi)}</div>${grid(current,dates,labels,date,true)}${monthRecords(current,dates,date)}`
   if(focus)(el.querySelector('[data-mstep="'+delta+'"]:enabled')||el.querySelector('[data-expand]')).focus({preventScroll:true})
  }
  el.onclick=e=>{
   const b=e.target.closest('button')
   if(b?.hasAttribute('data-expand')){
    usage.action('mini','expand')
    onExpand(monthKey(current))
   }
   else if(b?.dataset.mstep)move(Number(b.dataset.mstep))
  }
  el.onkeydown=e=>{
   if(!['ArrowLeft','ArrowRight'].includes(e.key))return
   e.preventDefault()
   e.stopPropagation()
   move(e.key==='ArrowLeft'?-1:1)
  }
  preview.attach(el,dates,number)
  move(0)
 }
 return {open,close,mini,screen:usage.screen,dismiss:preview.dismiss,order:(keys,allowed)=>selection(keys,allowed).order}
}

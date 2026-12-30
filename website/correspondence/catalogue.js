'use strict';

const pageSize = 50;
let collectionNames = {};
let collectionKeys = [];
const personFilters = [['sender', 'Sender', 'Any sender'], ['recipient', 'Recipient', 'Any recipient']];
const selectKeys = ['year', 'period', 'type', 'language'];
const months = 'january february march april may june july august september october november december'.split(' ');
const nameOrder = new Intl.Collator('en', {sensitivity: 'base', ignorePunctuation: true});

function plainSearch(text) {
  return String(text ?? '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase();
}

function isEnglish(label) {
  return /^(?:english|en|eng)(?:[-_][a-z0-9]+)*$/.test(plainSearch(label).trim());
}

function googleTranslatePage(page, languages) {
  const unspecified = /^(?:und|undetermined|unknown|uncertain|unidentified|unspecified|none|mixed|multilingual|mul|zxx)?$/;
  if (page.status !== 'text' || !page.text.trim() ||
      !languages.some(language => !isEnglish(language) && !unspecified.test(plainSearch(language).trim()))) {
    return null;
  }
  const url = new URL('https://translate.google.com/');
  url.search = new URLSearchParams({sl: 'auto', tl: 'en', op: 'translate'});
  // Large pages can exceed the text box or the URL after encoding. Let readers paste a passage instead.
  if (page.text.length <= 5000) {
    url.searchParams.set('text', page.text);
    if (url.href.length > 7500) url.searchParams.delete('text');
  }
  return url;
}

function catalogueEntry(item) {
  const year = item.date.match(/\b\d{4}\b/)?.[0];
  const writtenDate = plainSearch(item.date).match(/^(?:(\d{1,2})\s+)?([a-z]+)\s+\d{4}$/);
  const isoDate = item.date.match(/^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/);
  const monthIndex = isoDate ? Number(isoDate[1]) - 1 : months.indexOf(writtenDate?.[2]);
  const sortDate = `${year || '9999'}-${String(monthIndex < 0 ? 13 : monthIndex + 1).padStart(2, '0')}-${(isoDate?.[2] || writtenDate?.[1] || '32').padStart(2, '0')}`;
  return { item, collection: item.collection, year, month: months[monthIndex], sortDate, type: CMUArchive.documentGroup(item.genre),
    sender: personKey(item.sender), recipient: personKey(item.recipient),
    languages: (item.languages ?? []).map(plainSearch),
    search: CMUArchive.searchable(item) };
}

function languageOptions(entries) {
  const choices = new Map();
  for (const {item, languages} of entries) {
    languages.forEach((key, index) => {
      if (!choices.has(key)) choices.set(key, item.languages[index]);
    });
  }
  return [...choices].sort((a, b) => nameOrder.compare(a[1], b[1]));
}

function personKey(name) {
  const key = plainSearch(name).replace(/[^\p{L}\p{N}]/gu, '');
  return key === 'edouglass' ? 'earldouglass' : key;
}

function readNameFilter(params, field, labels) {
  return [...new Set(params.getAll(field).map(personKey).filter(key => labels.has(key)))];
}

// Interpret a named archive as a People search only for names in the public catalogue.
function namedArchiveSearch(state, choices) {
  if (!['all', 'people'].includes(state.scope) || /["“”]/u.test(state.q)) return state;
  const match = state.q.trim().match(/^(.+?)\s+correspondence\s+archives?$/i);
  if (!match) return state;
  const words = CMUArchive.searchTerms(match[1]);
  const known = words.length && personFilters.some(([field]) => choices[field].some(([, label]) => {
    const name = CMUArchive.searchTerms(label);
    return words.every(word => name.includes(word));
  }));
  return known ? {...state, q: match[1], scope: 'people'} : state;
}

function nameSelectionLabel(names, labels, empty = '') {
  return names.length > 1 ? names.length + ' selected' : labels.get(names[0]) || empty;
}

function personLabel(name) {
  const label = name.trim().replace(/^\(([^()]+)\)$/, '$1');
  const heading = label.split(/\s*[,()]/, 1)[0];
  // The archive uses the same sender and recipient fields for people and institutions.
  const organization = /&|\bc\/o\b|\b(?:ambassador|bank|co|commission|company|department|director|excellency|herald|institute|institution|insurance|line|lloyds|museum|office|of|railroad|railway|receiver|rr|times|trust|university)\b/i;
  if (organization.test(heading)) return name;
  const subject = heading.split(/\s+and\s+/i, 1)[0];
  const parts = subject.split(/\s+/);
  if (parts.length < 2) return name;
  let surname = parts.length - 1;
  while (surname > 1 && /^(?:d['’]|de|del|la|van|von)$/i.test(parts[surname - 1])) surname--;
  const givenNames = parts.slice(0, surname).join(' ');
  return `${parts.slice(surname).join(' ')}, ${givenNames}${label.slice(subject.length)}`;
}

const correspondentRoles={sent:'Sent by',received:'Received by',total:'Sent or received by'}

function readCorrespondent(params){
 const name=params.get('correspondent'), role=params.get('role')
 return name && Object.hasOwn(correspondentRoles,role) ? {name,role} : null
}

function countDocumentType(counts,type,flags){
 counts[type]=(counts[type]||0)+1
 if(flags&4)counts.telegrams=(counts.telegrams||0)+1
 else if(type==='letters')counts.letter=(counts.letter||0)+1
}

function matchesDocumentType(selected,type,flags){
 if(selected==='letter')return type==='letters'&&!(flags&4)
 if(selected==='telegrams')return Boolean(flags&4)
 return selected==='all'||selected===type
}

function typeCountsByCollection({groups,types,numbers}){
 const totals=Object.fromEntries(groups.map(key=>[key,{}]))
 for(const [group,type,,,,,flags] of numbers){
  countDocumentType(totals[groups[group]],types[type],flags)
 }
 return totals
}

function sumTypeCounts(totals,collections){
 const sum={}
 for(const collection of collections){
  for(const [type,count] of Object.entries(totals[collection]||{}))sum[type]=(sum[type]||0)+count
 }
 return sum
}

function resultsWithCounts(matches,index,{collection,type:selectedType}){
 const numbers=[],typeCounts={}
 const collectionCounts=Object.fromEntries(index.groups.map(key=>[key,0]))
 collectionCounts['']=0
 const selected=new Set(collection)
 for(const n of matches){
  const [group,position,,,,,flags]=index.numbers[n]
  const key=index.groups[group],type=index.types[position]
  const included=selected.has(key)
  if(included)countDocumentType(typeCounts,type,flags)
  if(!matchesDocumentType(selectedType,type,flags))continue
  collectionCounts[key]++
  collectionCounts['']++
  if(included)numbers.push(n)
 }
 return {numbers,typeCounts,collectionCounts}
}

function filtered(s,index,choices,counts){
 const {orders,numbers,groups,types}=index
 const story=s.story?new Set(counts.stories[s.story]):null
 let matches
 if(s.correspondent){
  const {name,role}=s.correspondent
  if(!index.correspondents||!Object.hasOwn(index.correspondents,name))return []
  const [sent,received]=index.correspondents[name]
  matches=new Set(role==='sent'?sent:role==='received'?received:sent.concat(received))
 }
 const group=new Set(s.collection.map(k=>groups.indexOf(k)))
 const senders=new Set(s.sender), recipients=new Set(s.recipient)
 const language=choices.language.findIndex(([key])=>key===s.language)
 return orders[s.order].filter(n=>{
  const [collection,type,year,from,to,languages,flags]=numbers[n]
  if(story&&!story.has(n)||matches&&!matches.has(n)||!group.has(collection))return false
  if(senders.size&&!senders.has(choices.sender[from]?.[0])||
     recipients.size&&!recipients.has(choices.recipient[to]?.[0]))return false
  if(s.language!=='all'&&!languages.includes(language))return false
  if(s.year!=='all'&&(year||'undated')!==s.year)return false
  if(!matchesDocumentType(s.type,types[type],flags))return false
  if(s.view==='source'&&(flags&2)||s.view==='text'&&!(flags&1)||s.view==='scans'&&(flags&3)!==2)return false
  if(s.start!=='all'&&year<s.start||s.end!=='all'&&(!year||year>s.end))return false
  if(s.period==='undated'&&year||s.period==='before'&&(!year||year>='1899')||
     s.period==='after'&&year<'1901'||s.period==='wyoming'&&year!=='1899'&&year!=='1900')return false
  return true
 })
}

function recordLink(id, directory = './') {
  const url = new URL(directory, location.href);
  url.searchParams.set('letter', id);
  return url.href;
}

function pageLink(filters, page) {
  const url = new URL('./', location.href);
  if (filters.correspondent) {
    url.searchParams.set('correspondent', filters.correspondent.name);
    url.searchParams.set('role', filters.correspondent.role);
  }
  if (!filters.collection.length) url.searchParams.set('collection', 'none');
  else if (filters.collection.length < collectionKeys.length) {
    for (const collection of filters.collection) url.searchParams.append('collection', collection);
  }
  for (const [key] of personFilters) {
    for (const value of filters[key]) url.searchParams.append(key, value);
  }
  for (const key of [...selectKeys, 'view', 'q']) {
    const value = filters[key];
    if (value && value !== 'all') url.searchParams.set(key, value);
  }
  if (page > 1) url.searchParams.set('page', page);
  return url;
}

function adjacentNumbers(pool, number, previous, next) {
  if (!pool) return previous === number && next === number ? [] : [previous, next];
  const length = pool.length;
  if (!length || (length === 1 && pool[0] === number)) return [];
  const i = pool.indexOf(number);
  if (i === -1) return [pool.at(-1), pool[0]];
  return [pool[(i + length - 1) % length], pool[(i + 1) % length]];
}

function recordSummary(record, letter) {
  if (record.editorialSummary) return record.editorialSummary;
  const summary = letter?.summary?.trim();
  const title = (letter?.archive_source?.title || record.item.title || '').trim();
  return summary && summary !== title ? summary : record.summary;
}

const plainName=r=>r.heading||r.from+(r.to?' to '+r.to:'')
const fmt=(r,long=false)=>r.item.date?(long?r.item.date:r.item.date.replace(/[A-Za-z]{4,}/,s=>s.slice(0,3))):'Undated'
function excerpt(s,length=355){
 const text=String(s||'').replace(/\s+/g,' ').trim()
 return text.length<=length?text:text.slice(0,length).replace(/\s+\S*$/,'')+'…'
}

function recordMetadata(r,letter){
 // A catalogue title can distinguish a copy even when its date and summary match.
 const heading=r.item.display_title||plainName(r)
 const source=String(r.item.node)
 const reference=source.length>12?'…'+source.slice(-8):source
 const title=heading+' · '+fmt(r)+' · '+r.collection+' correspondence · '+reference
 const description=excerpt([heading,fmt(r,true),recordSummary(r,letter)].filter(Boolean).join(' · '),200)
 return {title,description}
}

const guides={
  "ltr_81d0d7a16b54587cbbd19c873c4b4ee0": {
    "from": "Douglas Stewart",
    "to": "W. J. Holland",
    "summary": "Stewart answers Holland’s joke about the metric system and checks the shipping estimates for the French and German casts. Back in Pittsburgh, the museum is getting its coin displays ready for Founder’s Day.",
    "places": "Pittsburgh, Berlin, Germany, France",
    "terms": "Hampton packing measurements shipping volume coins Diplodocus casts",
    "excerpt": "first in cubic inches and then reduced to cubic yards",
    "stories": [
      "shipping"
    ]
  },
  "ltr_0b73e536089d55ae9e590c7289788321": {
    "from": "J. W. Hampton, Jr. & Co.",
    "to": "W. J. Holland",
    "summary": "Thirty-four cases of plaster casts are about to leave New York for Paris aboard La Gascogne. The brokers need Holland to settle one last question. Who will take charge of the cargo at Le Havre?",
    "places": "New York, Le Havre, Paris, France",
    "terms": "34 cases shipping freight steamship customs Diplodocus",
    "excerpt": "34 cases containing Plaster Casts",
    "stories": [
      "shipping"
    ]
  },
  "ltr_e6abfe7c97f1541db58f9104715cca05": {
    "from": "Earl Douglass",
    "to": "W. J. Holland",
    "summary": "Douglass thinks he’s found a single enormous dinosaur, buried intact in the Utah sandstone. Within weeks he’ll be writing about the remains of other animals mixed in with the first.",
    "places": "Carnegie Quarry, Jensen, Utah",
    "terms": "Apatosaurus louisae CM 3018 CM3018 holotype vertebrae skeleton dinosaur national monument",
    "excerpt": "one huge fellow all by himself",
    "stories": [
      "quarry"
    ]
  },
  "ltr_a4fd3b8939225a67adf25bc640446dfe": {
    "from": "August Brauer",
    "to": "W. J. Holland",
    "summary": "Brauer sends a cost estimate for the pedestal that will support the Berlin cast of Diplodocus. The museum has already asked its master joiner to take on the job.",
    "places": "Berlin, Germany",
    "terms": "Dippy casts reproduction museum",
    "excerpt": "",
    "stories": [
      "gifts"
    ]
  },
  "ltr_ad27d555e6215889ad68af9a3ec295a1": {
    "from": "E. Ray Lankester",
    "to": "W. J. Holland",
    "summary": "Lankester has measured the Reptile Gallery in London. Dippy’s tail will stop ten feet short of the wall, and its neck will arch over a walkway. Finding a day when both the King and Carnegie can attend may be harder.",
    "places": "London, England",
    "terms": "British Museum Natural History dinosaur Diplodocus Dippy trustees installation gift",
    "excerpt": "the head and neck projecting high above the gang-way",
    "stories": [
      "gifts"
    ]
  },
  "ltr_21ccb1a45a5c52dd85185b04063b50ed": {
    "from": "Douglas Stewart",
    "to": "James H. Cook",
    "summary": "With Holland overseas, the museum has a problem at Agate Springs. W. H. Utterback has bought equipment for the summer dig and then abruptly resigned. The museum still wants to excavate on Cook’s ranch.",
    "places": "Agate, Harrison, Nebraska",
    "terms": "quarry paleontology fossils fieldwork resignation labor funding",
    "excerpt": "give up the fossil business",
    "stories": []
  },
  "ltr_1a6a4825ff055c2b9b6d97850df3d922": {
    "from": "Earl Douglass",
    "to": "Douglas Stewart",
    "summary": "The crew is digging out the animal Douglass calls Brontosaurus, but fragments of other skeletons keep turning up. He tells Stewart that the team is collecting some of those finds along the way.",
    "places": "Carnegie Quarry, Utah",
    "terms": "dinosaur fossils excavation fieldwork",
    "excerpt": "parts of skeletons",
    "stories": [
      "quarry"
    ]
  },
  "ltr_df80e76ec314575abf7679d4c7446f91": {
    "from": "Union Pacific Railroad Co.",
    "to": "Carnegie Museum",
    "summary": "A railway freight record addressed to the museum survives among Jacob L. Wortman’s papers from the discovery of Diplodocus. It documents the shipping side of the expedition, years before the first European casts.",
    "places": "",
    "terms": "railroad freight bill financial records shipment expedition",
    "excerpt": "",
    "stories": [
      "shipping"
    ]
  },
  "ltr_dd72e19879ed511398d13a715a84d434": {
    "from": "Earl Douglass",
    "to": "W. J. Holland",
    "summary": "The bones now turn up at several points along the same bed. Douglass sends men to two more spots and sketches the position of the quarry for Holland. A softer layer of rock lets the crew reach behind the bones.",
    "places": "Carnegie Quarry, Utah",
    "terms": "drawing map excavation fieldwork quarry bed sandstone",
    "excerpt": "two other places in the same beds",
    "stories": [
      "quarry"
    ]
  },
  "ltr_d6607e06d3d55ae99f3ed24d24036e59": {
    "from": "W. J. Holland",
    "to": "Andrew Carnegie",
    "summary": "One Diplodocus is bound for Vienna. The next, destined for Bologna, needs replacement bones after the museum used its cast to assemble the original skeleton. Now Russia has a room in mind for another copy.",
    "places": "Pittsburgh, Vienna, Trieste, Austria, Bologna, Italy, St. Petersburg, Russia",
    "terms": "Dippy plaster casts reproduction transport Carnegie museum",
    "excerpt": "We have had to recast quite a number of the bones",
    "stories": [
      "shipping",
      "gifts"
    ]
  },
  "ltr_2cbdf64387be5248b7a4b6bf1cbb8a18": {
    "from": "Andrew Carnegie",
    "to": "W. J. Holland",
    "summary": "Carnegie writes to Holland about Diplodocus and the natural history museum in Paris. Skibo, Carnegie’s Scottish estate, also figures in the exchange as the men look ahead to spring.",
    "places": "Paris, France, Skibo, Scotland, Pittsburgh",
    "terms": "Dippy dinosaur gift Muséum national d’histoire naturelle",
    "excerpt": "",
    "stories": [
      "gifts"
    ]
  },
  "ltr_899308e72f705f1eafda696fa699529c": {
    "from": "Earl Douglass",
    "to": "W. J. Holland",
    "summary": "The museum wants a formal claim on the quarry. Douglass explains that the notice must run for sixty days in the Vernal Express, giving anyone with a competing claim time to object.",
    "places": "Vernal, Utah, Carnegie Quarry",
    "terms": "land patent placer claim legal rights notice filing fossil",
    "excerpt": "",
    "stories": [
      "claim"
    ]
  },
  "ltr_41b8544060715f84a4702482857f889a": {
    "from": "Earl Douglass",
    "to": "Douglas Stewart",
    "summary": "Douglass describes a sandstone ledge high above the Green River. Deep gullies cut across either end, giving the exposed ridge a crescent shape. His report places the quarry at the very top of that ledge.",
    "places": "Green River, Utah, Carnegie Quarry",
    "terms": "Jensen topography geology fieldwork dinosaur peak",
    "excerpt": "a segment of a circle",
    "stories": [
      "quarry"
    ]
  },
  "ltr_2582cca54f125521a5abb5cc095e884f": {
    "from": "W. J. Holland",
    "to": "J. J. Jusserand",
    "summary": "Holland writes in French to Jean Jules Jusserand about Diplodocus. The letter sits among the papers for Carnegie’s gifts abroad, a year before the plaster cast left for Paris.",
    "places": "France, Paris",
    "terms": "Dippy ambassador reproduction dinosaur gift French",
    "excerpt": "",
    "stories": [
      "gifts"
    ]
  },
  "ltr_b6f7f9b502e9567eb273763a4cbf590e": {
    "from": "Samuel Harden Church",
    "to": "",
    "summary": "The Pittsburgh Gazette Times covers a new book by Holland. The clipping brings the story of Diplodocus to South America, with a reference to the Museo de La Plata in Argentina.",
    "places": "Pittsburgh, La Plata, Argentina, South America",
    "terms": "Dippy dinosaurs museums press publications Gazette Times",
    "excerpt": "",
    "stories": []
  },
  "ltr_f0d9948bccde5696b76bfe3bee7fcb16": {
    "stories": [
      "claim"
    ]
  }
}
const firstID='ltr_e6abfe7c97f1541db58f9104715cca05'
const secondID='ltr_1a6a4825ff055c2b9b6d97850df3d922'
const specimenRef={
 [firstID]:{catalogue:'3018',layer:'paleontology-types',species:'Apatosaurus louisae',label:'Likely specimen'},
 ltr_bae1fa9fcda358ab8d834cd65086635e:{catalogue:'84',layer:'paleontology-types',species:'Diplodocus carnegii',label:'Excavation context'},
 ltr_ff1bfdcb9e925327953bf1ad59adcac4:{catalogue:'94',layer:'paleontology-axial',species:'Diplodocus carnegii',label:'Field season context'}
}
const typeName=entry=>{
 const genre=entry.item.genre||''
 if(/telegram/i.test(genre))return 'Telegram'
 if(/bill of lading/i.test(genre))return 'Bill of lading'
 if(/clipping/i.test(genre))return 'Press clipping'
 if(/map|drawing|photograph|^image$/i.test(genre))return /map/i.test(genre)?'Map':/photograph/i.test(genre)?'Photograph':/drawing/i.test(genre)?'Drawing':'Image'
 return ({letters:'Letter',reports:'Report or notes',business:'Financial record',visual:'Visual material',print:'Publication'})[entry.type]||genre||'Record'
}
const norm=s=>plainSearch(s).replace(/['’.]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim()
function entryFor(row, labels=collectionNames){
 const entry=catalogueEntry(row),id=row.id,guide=guides[id]||{},spec=specimenRef[id]
 const from=guide.from||row.sender||'',to=guide.to||row.recipient||'',type=typeName(entry)
 const heading=from&&to?'':row.display_title||row.title||row.item_id||'Untitled record'
 const label=labels[row.collection]
 const description=guide.summary||row.summary||row.evidence||''
 const context=[row.title?.split(' -- ')[0],row.series].filter((v,i,a)=>v&&v!==heading&&v!==label&&a.indexOf(v)===i)
 const fallback=context.length?context.join(' · '):row.holding||row.title||''
 const terms=guide.terms||'',places=guide.places||'',quote=guide.excerpt||''
 const specimen=spec?'CM '+spec.catalogue+' CM'+spec.catalogue+' CMNH '+spec.catalogue+' '+spec.species:''
 const textFields={people:[from,to,row.sender,row.recipient].join(' '),places:[places,row.title,description,row.evidence,row.series].join(' '),summary:description+' '+(row.summary||''),specimen,text:quote}
 const all=[entry.search,...Object.values(textFields),terms,label,type,row.display_title,row.collection==='diplodocus'?'Dippy Diplodocus':'',...(row.languages||[])].join(' ')
 const fields=Object.fromEntries(Object.entries({...textFields,all}).map(([key,val])=>[key,norm(val)]))
 return {id,item:row,entry,fields,from,to,heading,type,summary:description||fallback,editorialSummary:guide.summary,fallback:!description,places,excerpt:quote,paths:guide.stories||[],collection:label,letter:entry.type==='letters'&&type!=='Telegram',date:row.date,sort:entry.sortDate,ref:row.holding||row.item_id||'',language:(row.languages||[]).join(', ')}
}
const featured=Object.keys(guides)
const rank=r=>{const idx=featured.indexOf(r.id);return idx<0?(r.item.has_text?100:101):idx}
const chronological=(a,b)=>a.sort.localeCompare(b.sort)||a.id.localeCompare(b.id)

function calendarDate(r){
 const day=new Date(r.sort+'T00:00:00Z')
 if(Number.isFinite(+day)&&day.toISOString().slice(0,10)===r.sort)return r.sort
 const text=plainSearch(r.item.date).trim()
 if(/^\d{4}-(?:0[1-9]|1[0-2])$/.test(text))return text
 const [,name,year]=text.match(/^([a-z]+)\s+(\d{4})$/)||[]
 const month=months.indexOf(name)
 return month<0?'':year+'-'+String(month+1).padStart(2,'0')
}

async function start(){
 document.getElementById('loading').hidden=false
 try{
  const manifest=await CMUArchive.manifest()
  collectionNames=manifest.collections
  collectionKeys=Object.keys(collectionNames)
  await explorer(manifest)
 }catch(error){
  const el=document.getElementById('loading')
  el.hidden=false
  el.textContent='The archive could not be loaded. '
  const retry=document.createElement('button')
  retry.className='link'
  retry.textContent='Reload'
  retry.onclick=()=>location.reload()
  el.append(retry)
  console.error(error)
 }
}
// Read the same immutable profile list as the index, only on interest in a name.
function bindBiographies(root, tip, load) {
  let anchor, timer, loading, pinned, pending, profiles, focusOnLoad;
  function close() {
    clearTimeout(timer);
    clearTimeout(loading);
    pending = null;
    focusOnLoad = false;
    if (!anchor) return;
    anchor.setAttribute('aria-expanded','false');
    anchor.removeAttribute('aria-describedby');
    anchor = null;
    pinned = false;
    tip.hidden = true;
    tip.replaceChildren();
  }
  function place() {
    const box = anchor.getBoundingClientRect();
    const gap = 8, edge = 12;
    const below = innerHeight - box.bottom - gap - edge;
    const above = box.top - gap - edge;
    tip.style.maxHeight = Math.max(110, above, below)+'px';
    tip.hidden = false;
    const {width,height} = tip.getBoundingClientRect();
    const center = box.left + (box.width-width)/2;
    const top = height<=below || below>=above ? box.bottom+gap : box.top-gap-height;
    tip.style.left = Math.max(edge, Math.min(center, document.documentElement.clientWidth-width-edge))+'px';
    tip.style.top = Math.max(edge, Math.min(top, innerHeight-height-edge))+'px';
  }
  async function show(button) {
    clearTimeout(timer);
    pending = null;
    if (button===anchor) return;
    close();
    anchor = button;
    button.setAttribute('aria-expanded','true');
    button.setAttribute('aria-describedby',tip.id);
    const content = document.createElement('div');
    tip.replaceChildren(content);
    loading = setTimeout(()=>{content.textContent='Loading biography…';place()},250);
    try {
      const index = await (profiles ??= load().catch(error=>{profiles=null;throw error}));
      if (!tip.contains(content)) return;
      content.replaceChildren();
      for (const position of button.dataset.bio.split(',')) {
        const person = index[Number(position)];
        const heading = document.createElement('a');
        heading.className = 'profileName';
        heading.href = 'people.html?'+new URLSearchParams({q:person.name,exact:'1'});
        heading.textContent = person.name+(person.dates?' ('+person.dates+')':'');
        const body = document.createElement('p');
        body.textContent = person.bio;
        content.append(heading);
        if (person.identificationOnly) {
          const label = document.createElement('small');
          label.textContent = 'Identification note';
          content.append(label);
        }
        content.append(body);
        const article = CMUArchive.wikipedia(person);
        if (article) {
          const link = document.createElement('a');
          link.className = 'wikiLink';
          link.href = article.url;
          link.hreflang = article.lang;
          link.textContent = article.label;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          content.append(link);
        }
      }
    } catch {
      if (!tip.contains(content)) return;
      content.textContent='Biography unavailable. Try again in a moment.';
    }
    clearTimeout(loading);
    tip.scrollTop = 0;
    place();
    if (focusOnLoad && document.activeElement===button) tip.querySelector('a')?.focus({preventScroll:true});
  }
  function leave() {
    clearTimeout(timer);
    pending = null;
    if (!pinned) timer = setTimeout(close,180);
  }
  root.addEventListener('pointerover', e=>{
    const button = e.target.closest('[data-bio]');
    if (!button || e.pointerType==='touch') return;
    clearTimeout(timer);
    if (anchor===button) return;
    pending = button;
    timer = setTimeout(()=>show(button),160);
  });
  root.addEventListener('pointerout', e=>{
    if (e.pointerType!=='touch' && e.target.closest('[data-bio]')) leave();
  });
  tip.addEventListener('pointerenter', ()=>clearTimeout(timer));
  tip.addEventListener('pointerleave', leave);
  root.addEventListener('focusin', e=>{
    const button = e.target.closest('[data-bio]');
    if (button && button.matches(':focus-visible')) show(button);
    else if (!button) close();
  });
  root.addEventListener('click', e=>{
    const button = e.target.closest('[data-bio]');
    if (!button) return;
    if (button===anchor && pinned) return close();
    show(button);
    pinned = true;
    if (e.detail===0) {
      focusOnLoad = true;
      tip.querySelector('a')?.focus({preventScroll:true});
    }
  });
  document.addEventListener('pointerdown', e=>{
    if (anchor && !anchor.contains(e.target) && !tip.contains(e.target)) close();
  });
  root.addEventListener('scroll',close,{passive:true});
  window.addEventListener('resize',close);
  return (restoreFocus=false)=>{
    const active = Boolean(anchor || pending);
    if (restoreFocus && anchor && tip.contains(document.activeElement)) anchor.focus({preventScroll:true});
    close();
    return active;
  };
}

async function explorer(manifest){
const archiveTitle=document.title

const $=s=>document.querySelector(s),$$=s=>Array.from(document.querySelectorAll(s))
const icons={
 book:'M12 6q-4-3-10-2v15q6-1 10 2 4-3 10-2V4q-6-1-10 2v15',
 search:'M20.8 20.8l-5.1-5.1M18 10.4a7.6 7.6 0 1 1-15.2 0 7.6 7.6 0 1 1 15.2 0Z',
 filter:'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7zM13 10h4v4h-4zM7 16h4v4H7z',
 dice:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2Z M7.2 7.2h.4M16.4 7.2h.4M12 12h.4M7.2 16.8h.4M16.4 16.8h.4',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z M9 9a3 3 0 1 1 4.8 2.4q-1.8 1.1-1.8 2.6M12 17h.1',
 ext:'M14 4h6v6m-1-5L9.5 14.5M10 5H5q-1 0-1 1v13q0 1 1 1h13q1 0 1-1v-5',
 close:'M6 6l12 12M6 18L18 6',next:'M9 5l7 7-7 7',
 specimen:'M8 6H4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h15a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-4M6 11h11M6 15h6M9 3h5v4H9z'
}
const I=(k,c='')=>`<svg aria-hidden="true" class="${c}" viewBox="0 0 24 24"><path d="${icons[k]}"/></svg>`
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const ext=(href,label,c='inline')=>`<a class="${c}" target="_blank" rel="noopener noreferrer" href="${esc(href)}">${label} ${I('ext')}</a>`
function specimenLink(id){
 const r=specimenRef[id]
 const url=site+'atlas/?layer='+r.layer+'&record='+r.catalogue
 return `<a href="${esc(url)}" class="specLink" target="_blank" rel="noopener noreferrer" title="Open CM ${r.catalogue} in the Collection Atlas" aria-label="Open CM ${r.catalogue}, ${r.species}, in the Collection Atlas in a new tab">${highlight('CM '+r.catalogue)}${I('ext')}</a>`
}
const paper='https://npshistory.com/publications/dino/acm-v81n3-2013.pdf'
const landPaper='https://oiccpress.com/gcr/article/download/2720/827/834'
const book='https://pmc.ncbi.nlm.nih.gov/articles/PMC8793732/'
const paths=[
 ['quarry','1909 – 1923','One skeleton, then a quarry','How one dinosaur led Douglass to an entire hillside of bones.','Douglass first thought a single dinosaur lay in the sandstone. Follow his changing interpretation through the letters, a sketch and his later report on the quarry.'],
 ['shipping','1899 – 1909','Moving Dippy','A railway bill, a steamship and 34 cases of plaster casts.','A railway receipt survives from the original expedition. A decade later, museum staff were calculating cargo space and replacing broken bones to get casts across the Atlantic.'],
 ['gifts','1904 – 1909','A dinosaur for Europe','Where would London, Paris and Berlin put their Diplodocus?','From fitting a tail into a London gallery to recasting bones for Bologna, trace the negotiations and practical work behind Carnegie’s gifts.'],
 ['claim','1912 – 1915','Who owns the quarry?','A land claim hinges on whether fossil bones count as minerals.','The museum tried to secure the land around the dig. Notice in a local newspaper, a request for a rehearing and a telegram to a lawyer trace the dispute.']
]
const options=(pairs)=>pairs.map(([v,k])=>`<option value="${esc(v)}">${esc(k)}</option>`).join('')

Object.assign(icons,{
 forward:'M3 12h18m-7-7 7 7-7 7',open:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
 date:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM7 3v5m10-5v5M3 10h18M8 14h.2m3.8 0h.2m3.8 0h.2M8 17h.2m3.8 0h.2',
 back:'M20 12H4M11 5l-7 7 7 7',prev:'M15 5l-7 7 7 7',plus:'M5 12h14M12 5v14',minus:'M5 12h14',
 fit:'M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5 M8 8h8v8H8z',
 wide:'M3 5v14m18-14v14M7 12h10m-7-3-3 3 3 3m4 0 3-3-3-3',
 expand:'M14 4h6v6m0-6-7 7m-3 9H4v-6m0 6 7-7',
 copy:'M9 8h10q1 0 1 1v10q0 1-1 1H9q-1 0-1-1V9q0-1 1-1ZM4 15V5q0-1 1-1h10',
 info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 17v-6h-1m1-4h.1',
 lines:'M3 5h12M3 10h18M3 15h15M3 20h10',
 down:'M5 9l7 7 7-7',up:'M5 15l7-7 7 7',
 eye:'M2 12q10-16 20 0-10 16-20 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z'
})
$$('[data-i]').forEach(el=>el.outerHTML=I(el.dataset.i))

// The public manifest owns the collection labels and membership. The hand-picked
// story notes below are only used for IDs still present in the public indexes.
const site=new URL('../',location.href).href

const validID=id=>/^ltr_[a-f0-9]{32}$/.test(id)
const safeURL=value=>{
 try{const u=new URL(value);return ['https:','http:'].includes(u.protocol)?u.href:''}catch{return ''}
}
const sourceUrl=r=>safeURL(r?.item.source_url)
function spec1(r){
 const data=specimenRef[r.id]
 return data?`<div class="specRow">${I('specimen')} ${data.label} &nbsp;·&nbsp; ${specimenLink(r.id)}</div>`:''
}
const types={letters:'Letters and telegrams',letter:'Letters only',telegrams:'Telegrams',reports:'Reports, field notes and lists',business:'Claims and financial records',visual:'Maps, drawings and photographs',print:'Clippings and publications',other:'Other records'}
const count=n=>n.toLocaleString('en-US')
const {counts}=manifest
const lookup=new Map()
const byId=id=>lookup.get(id)
function remember(n,row){
 const r=byId(row.id)
 if(r)return r
 const value={...entryFor(row),number:n}
 lookup.set(row.id,value)
 return value
}
async function loadRows(numbers){
 const rows=await CMUArchive.rows(numbers)
 return rows.map((row,i)=>remember(numbers[i],row))
}
async function loadId(id){
 const saved=byId(id)
 if(saved)return saved
 const route=await CMUArchive.locate(id)
 if(!route)return null
 const [r]=await loadRows([route[0]])
 if(r.id!==id&&(await CMUArchive.directory()).aliases?.[id]!==r.id)throw new Error('Record lookup mismatch')
 return r
}
const stories=paths.filter(st=>counts.stories[st[0]]?.length)
const scopes={all:'All fields',people:'People',places:'Place references',text:'Letter text',summary:'Summaries',specimen:'Specimens'}
const filterKeys=[['year','Year','Any year'],['language','Language','Any language'],['view','Availability','All records'],['period','Period','All dates'],['start','From year','Earliest'],['end','To year','Latest']]
const choices=await CMUArchive.json(manifest.choices)
const years=choices.years.map(y=>[y,y])
const optionLists={year:[...years,['undated','Undated']],language:choices.language,start:years,end:years,
 view:[['text','With transcriptions'],['scans','Scans without text'],['source','Scans at source']],
 period:[['before','Before 1899'],['wyoming','1899–1900'],['after','1901 and later'],['undated','Undated']]}
for(const [key,,empty] of filterKeys)optionLists[key]=[['all',empty],...optionLists[key]]
const personLabels=Object.fromEntries(personFilters.map(([key])=>[key,new Map(choices[key])]))
$('#fields').innerHTML=personFilters.map(([key,label,empty])=>`<div class="nameField">
 <span id="${key}Label">${label}</span>
 <details class="namePicker" id="${key}">
  <summary aria-labelledby="${key}Label ${key}Value"><span id="${key}Value">${empty}</span>${I('down')}</summary>
  <div class="nameMenu">
   <div class="nameTools"><input type="search" aria-label="Find ${key} names" placeholder="Find a name" autocomplete="off">
    <button type="button" class="link" aria-label="Clear ${key} selections" disabled>Clear</button></div>
   <div class="nameOptions" role="group" aria-labelledby="${key}Label"></div>
   <p class="subtle noNames" role="status" hidden>No matching names</p>
  </div>
 </details></div>`).join('')+
 filterKeys.map(([k,label])=>`<label>${label}<select id="${k}">${options(optionLists[k])}</select></label>`).join('')

function bindNamePicker(picker, labels, empty){
 const summary=picker.querySelector('summary'), value=summary.querySelector('span')
 const find=picker.querySelector('input'), clear=picker.querySelector('button')
 const list=picker.querySelector('.nameOptions'), noNames=picker.querySelector('.noNames')
 const names=Array.from(labels,([key,label])=>[key,label,personKey(label)])
 let selected=new Set()
 function updateSummary(){
  value.textContent=nameSelectionLabel([...selected],labels,empty)
  clear.disabled=!selected.size
 }
 function showNames(){
  const words=find.value.trim().split(/\s+/).map(personKey).filter(Boolean)
  const matches=names.filter(([,,name])=>words.every(word=>name.includes(word)))
  list.innerHTML=matches.map(([key,label])=>`<label><input type="checkbox" value="${esc(key)}" ${selected.has(key)?'checked':''}><span>${esc(label)}</span></label>`).join('')
  list.scrollTop=0
  noNames.hidden=Boolean(matches.length)
 }
 picker.ontoggle=()=>{if(picker.open)showNames()}
 find.oninput=e=>{e.stopPropagation();showNames()}
 list.oninput=e=>{
  const box=e.target
  if(box.checked)selected.add(box.value)
  else selected.delete(box.value)
  updateSummary()
 }
 clear.onclick=e=>{
  selected.clear()
  for(const box of list.querySelectorAll('input:checked'))box.checked=false
  if(e.detail===0)find.focus({preventScroll:true})
  updateSummary()
  filterCount()
 }
 picker.addEventListener('focusout',e=>{
  if(e.relatedTarget&&!picker.contains(e.relatedTarget))picker.open=false
 })
 picker.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&picker.open){
   e.preventDefault();e.stopPropagation()
   picker.open=false;summary.focus({preventScroll:true})
  }else if(e.key==='Enter'&&e.target===find&&!e.isComposing){
   e.preventDefault();list.querySelector('input')?.focus()
  }
 })
 return {
  read:()=>[...selected],
  reset(names){
   picker.open=false
   find.value=''
   selected=new Set(names)
   updateSummary()
  }
 }
}
const namePickers=Object.fromEntries(personFilters.map(([key,,empty])=>[key,bindNamePicker($('#'+key),personLabels[key],empty)]))
document.addEventListener('pointerdown',e=>{
 for(const picker of $$('.namePicker[open]'))if(!picker.contains(e.target))picker.open=false
})
$('#docType').innerHTML=options([['all','All document types'],...Object.entries(types)])
$('#tabs').innerHTML=[['','All collections'],...Object.entries(collectionNames)].map(([key,label])=>
 `<button data-group="${esc(key)}">${esc(label)}${key==='diplodocus'?'<span class="wide">(Dippy)</span>':''}<small></small></button>`).join('')
const collectionButtons=$$('#tabs [data-group]')
const collectionTotals={'':manifest.records,...counts.collections}
$('#choices').innerHTML=Object.entries(collectionNames).map(([key,label])=>`<label><input name="collection" type="checkbox" value="${esc(key)}">${esc(label)}</label>`).join('')
$('#stories').innerHTML=stories.map(([key,range,name,description])=>`<button class="story" data-story="${key}"><time>${range}</time><strong>${name}</strong><span class="teaser">${description}</span></button>`).join('')
$('#paths').hidden=!stories.length
$('#types').innerHTML=Object.entries(types).map(([key,label])=>
 `<button class="typebtn" data-type="${key}">${label}<small></small></button>`).join('')
const typeButtons=$$('.typebtn')
const clean=()=>({collection:collectionKeys.slice(),correspondent:null,sender:[],recipient:[],q:'',type:'all',scope:'all',order:'Featured',story:'',page:1,...Object.fromEntries(filterKeys.map(([k])=>[k,'all']))})
let S,visible=[],version=0,openVersion=0,dialog=$('#dialog'),current=null,openedBy=null,filterOpen=false
let calendarNumbers=null
const small=()=>matchMedia('(max-width:740px)').matches
const params=()=>new URLSearchParams(location.search)
const description=$('meta[name="description"]')
const archiveDescription=description.content
function selectedCollection(){
 const keys=params().getAll('collection')
 return keys.length===1&&collectionKeys.includes(keys[0])?keys[0]:''
}
function browseMetadata(){
 const key=selectedCollection(),label=collectionNames[key]
 document.title=S.calendar?calendarTitle(S.calendar):key?label+' correspondence | CMNH archive':archiveTitle
 description.content=key?'Browse the '+label+' collection of historical correspondence. Read public documents, original scans and transcriptions.':archiveDescription
}
// discovery.js owns the canonical link and domain. Its initial collection list
// can predate the public manifest. Extend that same link after its title update.
function collectionCanonical(){
 const link=$('link[rel="canonical"]'),p=params()
 if(!link||p.has('letter')||!p.has('collection'))return
 const url=new URL(link.href),key=selectedCollection()
 if(key&&!url.search)url.searchParams.set('collection',key)
 if(!key&&url.searchParams.has('collection'))url.search=''
 if(link.href!==url.href)link.href=url.href
}
new MutationObserver(collectionCanonical).observe($('title'),{childList:true,subtree:true})
window.addEventListener('pageshow',collectionCanonical)
function readURL(){
 const p=params(),s=clean(),keys=p.getAll('collection').flatMap(v=>v.split(','))
 if(keys.includes('none')||keys.some(k=>collectionKeys.includes(k)))s.collection=collectionKeys.filter(k=>keys.includes(k))
 for(const [k] of personFilters)s[k]=readNameFilter(p,k,personLabels[k])
 for(const [k] of filterKeys){
  let v=p.get(k)
  if(k==='language')v=plainSearch(v)
  if(optionLists[k].some(o=>o[0]===v))s[k]=v
 }
 if(Object.hasOwn(types,p.get('type')))s.type=p.get('type')
 s.correspondent=readCorrespondent(p)
 if(Object.hasOwn(scopes,p.get('scope')))s.scope=p.get('scope')
 if(stories.some(st=>st[0]===p.get('story')))s.story=p.get('story')
 if(Array.from($('#order').options).some(o=>o.value===p.get('order')))s.order=p.get('order')
 s.q=(p.get('q')||'').slice(0,200)
 s.page=Math.max(1,parseInt(p.get('page'),10)||1)
 if(manifest.calendar&&p.has('calendar')){
  const value=p.get('calendar')
  s.calendar=/^\d{4}-(?:0[1-9]|1[0-2])$/.test(value)?value:'auto'
 }
 return namedArchiveSearch(s,choices)
}
function pageURL(id=''){
 const url=pageLink(S,S.page)
 for(const k of ['scope','start','end','order','story'])if(S[k]&&S[k]!==clean()[k])url.searchParams.set(k,S[k])
 if(id)url.searchParams.set('letter',id)
 if(S.calendar)url.searchParams.set('calendar',S.calendar)
 return url
}
function visit(url,replace=false,state={}){
 history[replace?'replaceState':'pushState'](state,'',url)
}
let filterIndex
let typeTotals=counts.typesByCollection
async function getFilters(){
 if(!filterIndex){
  filterIndex=await CMUArchive.json((await CMUArchive.directory()).filters)
  typeTotals??=typeCountsByCollection(filterIndex)
 }
 return filterIndex
}
function renderCollectionCounts(totals){
 for(const button of collectionButtons){
  const key=button.dataset.group
  button.querySelector('small').textContent=totals?count(totals[key]||0):'—'
 }
}
function renderTypeCounts(totals){
 for(const button of typeButtons){
  const key=button.dataset.type
  button.setAttribute('aria-pressed',key===S.type)
  button.querySelector('small').textContent=totals?count(totals[key]||0):'—'
 }
}
function updateTypeCounts(){
 if(usesSearchFilters(S))return renderTypeCounts()
 let totals
 if(typeTotals)totals=sumTypeCounts(typeTotals,S.collection)
 else if(!S.collection.length)totals={}
 else if(S.collection.length===collectionKeys.length){
  totals={...counts.types,letter:(counts.types.letters||0)-(counts.types.telegrams||0)}
 }
 renderTypeCounts(totals)
 if(!totals){
  const seq=version
  getFilters().then(()=>{if(seq===version)updateTypeCounts()}).catch(()=>{})
 }
}
function isTranscribedLetter(n){
 const [,type,,,,,flags]=filterIndex.numbers[n]
 return filterIndex.types[type]==='letters'&&(flags&5)===1
}
const fullText=letter=>letter.pages.flatMap(p=>[p.text,...(p.annotations||[]).map(a=>a.text)]).join(' ')
async function search(s,seq){
 const candidates=filtered(s,await getFilters(),choices,counts)
 const words=[...new Set(CMUArchive.searchTerms(s.q))]
 if(!words.length)return candidates
 const scope=s.scope
 const quoted=[...s.q.matchAll(/["“]([^"”]+)["”]/gu)].map(m=>norm(m[1])).filter(Boolean)
 const useText=['all','text','places'].includes(scope)
 const tests=await Promise.all(words.map(word=>CMUArchive.postings(word,scope)))
 const found=candidates.filter(n=>tests.every(t=>t.hits.has(n)||t.candidates.has(n)))
 // Only ambiguous substrings and quoted phrases need the original fields.
 let cursor=0
 const keep=new Set()
 await Promise.all(Array.from({length:Math.min(6,found.length)},async()=>{
  while(seq===version&&cursor<found.length){
   const n=found[cursor++]
   if(!quoted.length&&tests.every(t=>t.exact||t.hits.has(n))){keep.add(n);continue}
   const [row]=await CMUArchive.rows([n])
   const fields=entryFor(row).fields[scope]
   if(!tests.every(t=>t.hits.has(n)||fields.includes(norm(t.word))))continue
   const missing=quoted.filter(q=>!fields.includes(q))
   if(missing.length){
    if(!useText)continue
    const body=norm(fullText((await CMUArchive.read(row)).letter))
    if(!missing.every(q=>body.includes(q)))continue
   }
   keep.add(n)
  }
 }))
 return found.filter(n=>keep.has(n))
}
function usesSearchFilters(s){
 return s.q||s.correspondent||s.sender.length||s.recipient.length||s.story||filterKeys.some(([key])=>s[key]!=='all')
}
function needsFilteredCounts(s){
 return s.type!=='all'||usesSearchFilters(s)
}
function simpleGroup(s){
 if(needsFilteredCounts(s)||s.order!=='Featured')return null
 if(s.collection.length===collectionKeys.length)return ''
 return s.collection.length===1?s.collection[0]:null
}
async function results(s,seq){
 const group=simpleGroup(s)
 if(group!==null&&s.page===1){
  const first=await CMUArchive.json(manifest.first[group])
  return {numbers:null,rows:first.map(([n,row])=>remember(n,row)),
   total:group?counts.collections[group]:manifest.records}
 }
 const scoped=needsFilteredCounts(s)
 // Search once across collections and types, then count each choice with the other filters applied.
 const matches=await search(scoped?{...s,collection:collectionKeys,type:'all'}:s,seq)
 if(seq!==version)return
 const result=scoped?resultsWithCounts(matches,filterIndex,s):{numbers:matches}
 const {numbers}=result
 const page=Math.min(s.page,Math.max(1,Math.ceil(numbers.length/pageSize)))
 const rows=await loadRows(numbers.slice((page-1)*pageSize,page*pageSize))
 return {...result,rows,total:numbers.length}
}

function highlight(text){
 const words=S.q.replace(/["“”]/g,'').split(/\s+/).filter(w=>w.length>1).map(w=>w.replace(/[.*+?^$\x60{}()|[\]\\]/g,'\\$&'))
 if(!words.length)return esc(text)
 const exp=new RegExp('('+words.join('|')+')','gi')
 return text.split(exp).map((v,i)=>i%2?'<mark>'+esc(v)+'</mark>':esc(v)).join('')
}
function name(r){return r.heading?highlight(r.heading):highlight(r.from)+(r.to?' <i>to</i> <span class="recipient">'+highlight(r.to)+'</span>':'')}

function hint(){
 const scope=$('#scope').value
 let p={all:innerWidth<=740?'Search letters and records':innerWidth<=1030?'Names, text, places or dates':'Search letter text, names, places, dates or specimen numbers',people:'Sender or recipient',text:'Words in transcripts',summary:'Words in the summaries',places:'City, country or locality',specimen:'Catalogue number or species'}
 $('#docType').options[0].textContent=innerWidth<365?'All types':'All document types'
 $('#term').placeholder=p[scope]
 $('#removeText').hidden=!$('#term').value
}

function openPanel(title,html,side=false){
 calendar?.dismiss()
 if(!dialog.open)openedBy=document.activeElement
 dialog.className=side?'side':''
 $('#dlgTitle').textContent=title
 $('#panel').innerHTML=html
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
 $('#cap button').focus({preventScroll:true})
}
function closePanel(){if(dialog.open)dialog.close()}
dialog.addEventListener('close',()=>{if(!dialog.open&&openedBy?.isConnected)openedBy.focus({preventScroll:true})})
dialog.addEventListener('click',e=>{if(e.target===dialog){const b=dialog.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)closePanel()}})

function credit(){
 openPanel('Licensing & attribution',`<div class="prose">
 <h3>Historical letters and scans</h3>
 <p>Use the source link on the record to check credit and reuse information for the original material. Rights can vary from item to item.</p>
 <p>The Diplodocus and Earl Douglass collections are held by Carnegie Museum of Natural History. The Andrew Carnegie correspondence is held by Carnegie Library of Pittsburgh, William R. Oliver Special Collections Room.</p>
 <h3>Citing a letter</h3>
 <p>Include the writer, recipient, date, collection, repository and archival reference. Link to the original record when possible.</p>

 <h3>Transcriptions and editorial work</h3>
 <p>Credit the correspondence project separately when using its transcriptions or original summaries. Include a link and identify any changes. The project’s licensing page explains its terms for original material.</p>
 <p>${ext(site+'licensing/','Full licensing policy')}</p>
 <h3>Research and illustration credits</h3>
 <p>Quarry selections draw on Kenneth Carpenter’s ${ext(paper,'2013 study of the Carnegie Quarry')} and ${ext(landPaper,'2018 history of Dinosaur National Monument')}. The specimen identification also draws on ${ext(book,'Taylor (2022)')}.</p>
 <p>Header bird from Mark Catesby, <em>The Purple Jack Daw</em>, National Gallery of Art, 1973.26.20.</p>
 <p><bird-contact></bird-contact></p></div>`)
}

function readAction(r){
 return `<a class="readerAction" data-reader="${r.id}" href="${esc(pageURL(r.id).href)}">${I('book')} ${r.letter?'Read letter':r.type==='Telegram'?'Read telegram':'Read document'}</a>`
}
function readingNote(r){
 const n=r.item.scans
 if(!n)return r.item.has_text?'Transcribed · Scans at source':'Scans at source'
 return (n===1?'1 page':n+' pages')+(r.item.has_text?' · Transcribed':' · Scans only')
}
function row(r){
 const tag=r.item.has_text?'':r.item.scans?'Scans only':'Scans at source'
 return `<article class="record"><time>${highlight(fmt(r))}</time>
 <div class="words"><h3><a data-reader="${r.id}" href="${esc(pageURL(r.id).href)}" aria-label="${titleFor(r)}">${name(r)} ${I('next')}</a></h3>
 ${r.summary?`<p class="summary ${r.fallback?'fallback':''}">${highlight(excerpt(r.summary))}</p>`:''}
 ${r.excerpt&&S.q&&norm(r.excerpt).includes(norm(S.q))?`<p class="extra">“${highlight(r.excerpt)}”</p>`:''}
 ${spec1(r)}</div>
 <div class="recordMeta"><span class="recordCollection"><b>${esc(r.collection)}</b>${tag?`<small>${tag}</small>`:''}</span>
 <span class="recordType">${esc(r.type)}</span><button type="button" class="recordDetailsButton" data-item="${r.id}" aria-label="Details for ${titleFor(r)}">Details</button></div></article>`
}
function filterChips(){
 const selected=[]
 if(S.correspondent)selected.push(['correspondent',correspondentRoles[S.correspondent.role]+' · '+S.correspondent.name])
 if(S.q)selected.push(['q',(S.scope==='all'?'':scopes[S.scope]+' · ')+S.q])
 if(S.collection.length!==collectionKeys.length)selected.push(['collection',S.collection.map(k=>collectionNames[k]).join(', ')||'No collections'])
 if(S.type!=='all')selected.push(['type',types[S.type]])
 const story=stories.find(([key])=>key===S.story)
 if(story)selected.push(['story','Story · '+story[2]])
 for(const [k,label] of personFilters){
  for(const name of S[k])selected.push([k,label+' · '+(personLabels[k].get(name)||name),name])
 }
 filterKeys.forEach(([k,n])=>{if(S[k]!=='all')selected.push([k,n+' · '+(optionLists[k].find(([v])=>v===S[k])?.[1]||S[k])])})
 return selected.map(([key,label,name])=>`<button type="button" class="tag" data-remove="${key}"${name?` data-person="${esc(name)}"`:''} aria-label="Remove ${esc(label)}"><span>${esc(label)}</span>${I('close')}</button>`).join('')
}
// Keep calendar assets off the normal catalogue path. The reader starts the
// optional month request alongside its record and never waits for it to render.
let calendar,calendarPromise,calendarStyle,monthTimer
function calendarCSS(){
 if(!calendarStyle)calendarStyle=new Promise((resolve,reject)=>{
  const link=document.createElement('link')
  link.rel='stylesheet'
  link.href='calendar.css?v=8'
  link.onload=resolve
  link.onerror=()=>{link.remove();calendarStyle=null;reject(new Error('Calendar styles unavailable'))}
  document.head.append(link)
 })
 return calendarStyle
}
function getCalendar(){
 if(!calendarPromise)calendarPromise=Promise.all([
  import('./calendar.js?v=9'),CMUArchive.json(manifest.calendar.file),calendarCSS()
 ]).then(([module,index])=>{
  calendar=module.createCalendar(index,{
   root:$('#calendar'),popup:$('#letterPop'),groups:collectionNames,esc,icon:I,analytics:window.CMBirdsAnalytics,
   load:(ref,date)=>previewRecord(ref,date,index),onMonth:rememberMonth,onExpand:openCalendar,
   onFilter:collection=>openCalendar(S.calendar,{collection})
  })
  return calendar
 }).catch(err=>{calendarPromise=null;throw err})
 return calendarPromise
}
function hasMonth(r){
 return manifest.calendar&&calendarDate(r)&&S.collection.includes(r.item.collection)
}
async function previewRecord({key,number},date,index){
 let r
 for(const entry of lookup.values())if(entry.number===number){r=entry;break}
 if(!r){
  const [row]=await CMUArchive.rows([number],index)
  r=entryFor(row)
 }
 const row=r.item
 const expected=calendarDate(r)||'other'
 if(expected!==date||row.collection!==key||!validID(r.id))throw new Error('Calendar row mismatch')
 const heading=r.from&&r.to?`<span>${esc(r.from)}</span> <span><i>to</i> ${esc(r.to)}</span>`:esc(r.heading)
 const words=r.fallback?readingNote(r):excerpt(r.summary,164)
 const action=r.letter?'Read letter':r.type==='Telegram'?'Read telegram':'Read document'
 const html=`<a class="letterLink" data-reader="${r.id}" href="${esc(pageURL(r.id).href)}">
  <span class="keyLine"><span class="dot ${esc(key)}"></span><span>${esc(r.collection)} · ${esc(r.type)}${date==='other'?' · '+esc(fmt(r,true)):''}</span></span>
  <span class="letterName">${heading}</span>
  <span class="letterWords">${esc(words)}</span>
  <span class="openWords">${action} ${I('forward')}</span></a>`
 // Retain the row only on activation. The reader can start fetching the letter
 // alongside its navigation data without looking up the same row by ID first.
 return {html,onOpen:()=>remember(number,row)}
}
const calendarTitle=month=>'Correspondence calendar'+(month==='auto'?'':' - '+month)
function rememberMonth(month){
 if(readerOn||!S.calendar||month===S.calendar)return
 S.calendar=month
 document.title=calendarTitle(month)
 clearTimeout(monthTimer)
 monthTimer=setTimeout(()=>{
  if(!readerOn&&S.calendar===month)visit(pageURL(),true,history.state)
 },180)
}
function removeFilter(key,name){
 if(name&&(key==='sender'||key==='recipient'))S[key]=S[key].filter(value=>value!==name)
 else S[key]=clean()[key]
 if(key==='q')S.scope='all'
}
function openCalendar(month,{collection,clearFilters,remove,highlight=history.state?.calendarHighlight}={}){
 visit(readerOn||!S.calendar?location.href:pageURL(),true,{...history.state,y:readerOn?G.scrollTop:scrollY})
 if(clearFilters)S={...clean(),collection:S.collection,order:S.order}
 if(collection!==undefined){
  S.collection=collection?[collection]:collectionKeys.slice()
  S.page=1
 }
 if(remove){
  removeFilter(...remove)
  S.page=1
 }
 S.calendar=month
 visit(pageURL(),false,month&&highlight?{calendarHighlight:highlight}:{})
 return refresh(false,{y:0,focusCalendar:true})
}
function calendarEntry(){
 const entry=$('#calendarEntry')
 const years=S.collection.flatMap(k=>manifest.calendar?.years[k]||[])
 entry.hidden=!manifest.calendar||!S.collection.length
 if(entry.hidden)return
 const lo=Math.min(...years),hi=Math.max(...years)
 entry.querySelector('small').textContent=years.length?(lo===hi?lo:lo+'–'+hi):'Other dates'
 const keys=S.collection.filter(k=>manifest.calendar.years[k])
 // Decorative calendar glyph. Date cells are only built on opening the calendar.
 entry.querySelector('.calSample').innerHTML=Array.from({length:28},(_,i)=>{
  const k=[2,5,8,9,12,15,17,19,20,22,25,26].includes(i)?keys[i%keys.length]:''
  return `<b class="${esc(k)}"></b>`
 }).join('')
}
async function showCalendar(seq,route){
 const root=$('#calendar')
 browseMetadata()
 root.innerHTML='<p class="wrap calendarMessage" role="status">Loading the calendar…</p>'
 try{
  const [view,numbers]=await Promise.all([getCalendar(),simpleGroup(S)===null?search(S,seq):null])
  if(seq!==version)return
  calendarNumbers=numbers?new Set(numbers):null
  view.open(S.collection,S.calendar==='auto'?'':S.calendar,calendarNumbers,{
   filterChips:filterChips(),hasFilters:Boolean(needsFilteredCounts(S)),
   highlight:history.state?.calendarHighlight
  })
  // A shared letter URL can restore a calendar behind the reader.
  if(!route?.letter)view.screen('calendar')
  if(route?.focusCalendar)root.querySelector('h1')?.focus({preventScroll:true})
 }catch{
  if(seq!==version)return
  calendarNumbers=new Set()
  root.innerHTML='<p class="wrap calendarMessage" role="alert">The calendar could not be loaded. <button class="link" data-act="retry">Try again</button></p>'
 }
 if(route?.letter)await startReader(route.letter,false,route.y)
 else window.scrollTo(0,route?.y||0)
}
function populate(){
 calendarEntry()
 const people=$('#peopleEntry')
 people.hidden=!manifest.people
 people.href='people.html'+(S.collection.length===1?'?collection='+encodeURIComponent(S.collection[0]):'')
 $('#term').value=S.q;$('#scope').value=S.scope;hint()
 $('#docType').value=S.type;$('#order').value=S.order
 syncFilters()
 const applied=filterKeys.filter(([k])=>S[k]!=='all').length+personFilters.filter(([k])=>S[k].length).length
 $('#filterCount').textContent=applied||''
 collectionButtons.forEach(b=>b.setAttribute('aria-pressed',b.dataset.group?S.collection.length===1&&S.collection.includes(b.dataset.group):S.collection.length===collectionKeys.length))
 renderCollectionCounts(needsFilteredCounts(S)?null:collectionTotals)
 $$('.story').forEach(b=>b.setAttribute('aria-pressed',b.dataset.story===S.story))
 updateTypeCounts()
 const st=stories.find(t=>t[0]===S.story)
 $('#feature').innerHTML=st?`<div class="feature"><div class="row"><div><span class="eyebrow">Explore by story &nbsp;·&nbsp; ${st[1]}</span><h3>${st[2]}</h3></div><button class="icon" data-remove="story" aria-label="Close story">${I('close')}</button></div><p>${st[4]}</p></div>`:''
 const chips=filterChips()
 $('#chips').innerHTML=chips+(chips?'<button type="button" class="link" data-act="reset">Clear all</button>':'')
}
function draw({rows,total:n,numbers,typeCounts,collectionCounts}){
 visible=numbers
 if(collectionCounts)renderCollectionCounts(collectionCounts)
 if(typeCounts)renderTypeCounts(typeCounts)
 // Earlier pages can be read back from their bounded file cache.
 lookup.clear()
 for(const r of rows)lookup.set(r.id,r)
 const maxPage=Math.max(1,Math.ceil(n/pageSize))
 S.page=Math.min(maxPage,S.page)
 const from=(S.page-1)*pageSize
 $('#amount').textContent=count(n)
 $('#random').disabled=!n
 $('#list').innerHTML=n?rows.map(row).join(''):'<div class="empty"><h3>No matching records</h3><p>Try a different name or a wider date range.</p><button class="btn" data-act="reset">Clear all filters</button></div>'
 $('#status').textContent=n?`Showing ${count(from+1)}–${count(Math.min(from+pageSize,n))} of ${count(n)} records`:'No matches'
 $('#pager').innerHTML=maxPage<=1?'':`<button class="btn small" data-page="${S.page-1}" ${S.page===1?'disabled':''}>Previous</button><select aria-label="Results page" id="resultsPage">${Array.from({length:maxPage},(_,i)=>`<option value="${i+1}" ${i+1===S.page?'selected':''}>Page ${i+1} of ${maxPage}</option>`).join('')}</select><button class="btn small" data-page="${S.page+1}" ${S.page===maxPage?'disabled':''}>Next</button>`
}
function focusResults(){
 $('#records').scrollIntoView({block:'start'})
 $('#sectionTitle').focus({preventScroll:true})
}
function showList(y=0){
 closeBio()
 calendar?.dismiss()
 readerOn=false;G.hidden=true;G.innerHTML='';$('#explorer').hidden=false
 document.body.classList.remove('hasReader')
 browseMetadata()
 window.scrollTo(0,y)
}
async function refresh(scroll=false,route=null){
 const seq=++version
 ++openVersion
 closePanel();setFilters(false)
 if(readerOn)showList()
 if(!route)S.page=1
 populate()
 clearTimeout(monthTimer)
 calendarNumbers=null
 calendar?.close()
 document.body.classList.toggle('withCalendar',!!S.calendar)
 $('#calendar').hidden=$('#closeCalendar').hidden=!S.calendar
 if(!route)visit(pageURL())
 if(S.calendar)return showCalendar(seq,route)
 calendar?.screen('archive')
 browseMetadata()
 $('#amount').textContent='';$('#random').disabled=true
 $('#list').innerHTML='<p role="status" class="empty">Searching the archive…</p>'
 $('#status').textContent='';$('#pager').innerHTML=''
 if(scroll)focusResults()
 try{
  const found=await results(S,seq)
  if(seq!==version)return
  draw(found)
  if(route?.letter)await startReader(route.letter,false,route.y)
  else if(route&&!route.pageOnly)window.scrollTo(0,route.y||0)
 }catch(err){
  if(seq!==version)return
  visible=[]
  $('#list').innerHTML='<div class="empty" role="alert">The search index could not be loaded. <button class="link" data-act="retry">Try again</button></div>'
  console.error(err)
 }
}
function goResults(page){
 S.page=Number(page);visit(pageURL());refresh(true,{pageOnly:true})
}
function setFilters(on){
 filterOpen=on;$('#filters').hidden=!on;$('#filterButton').setAttribute('aria-expanded',on)
 if(on)filterCount()
}
function syncFilters(){
 for(const [k] of personFilters)namePickers[k].reset(S[k])
 for(const [k] of filterKeys)$('#'+k).value=S[k]
 $$('#choices input').forEach(b=>b.checked=S.collection.includes(b.value))
}
function readForm(){
 const s={...S,scope:$('#scope').value,q:$('#term').value.trim(),collection:$$('#choices input:checked').map(b=>b.value)}
 for(const [k] of personFilters)s[k]=namePickers[k].read()
 for(const [k] of filterKeys)s[k]=$('#'+k).value
 return s
}
function filterCount(){
 const s=readForm()
 const invalid=s.start!=='all'&&s.end!=='all'&&s.start>s.end
 const el=$('#howmany')
 if(invalid)el.textContent='End year must follow start year'
 else if(filterIndex)el.textContent=count(filtered(s,filterIndex,choices,counts).length)+' records before text search'
 else if(filterOpen)getFilters().then(()=>{if(filterOpen)filterCount()}).catch(()=>{el.textContent='Counts unavailable'})
 $('#filters .primary').disabled=invalid
 return !invalid
}
async function randomRecord(){
 const seq=version
 try{
  const numbers=visible??filtered(S,await getFilters(),choices,counts)
  if(!numbers.length||seq!==version)return
  const letters=S.type==='all'?numbers.filter(isTranscribedLetter):[]
  const pool=letters.length?letters:numbers
  const [r]=await loadRows([pool[Math.floor(Math.random()*pool.length)]])
  if(seq===version){window.CMBirdsAnalytics?.event('correspondence-random');startReader(r.id)}
 }catch{if(seq===version)notifyReader('Could not load a random record.')}
}
function submit(){
 if(!filterCount()){setFilters(true);$('#end').focus();return}
 S=namedArchiveSearch(readForm(),choices);window.CMBirdsAnalytics?.event('correspondence-search');refresh(true)
}
$('#find').addEventListener('submit',e=>{e.preventDefault();submit()})
$('#find').addEventListener('input',()=>{hint();if(filterOpen)filterCount()})
$('#scope').onchange=()=>{hint();if($('#term').value.trim()&&!filterOpen)submit();else $('#term').focus()}
$('#docType').onchange=e=>{S.type=e.target.value;refresh()}
$('#order').onchange=e=>{S.order=e.target.value;refresh()}
$('#pager').onchange=e=>goResults(e.target.value)
document.addEventListener('click',e=>{
 const b=e.target.closest('button,[data-reader]')
 if(!b||b.disabled||e.defaultPrevented)return
 const d=b.dataset
 if(d.reader){
  if(b.tagName==='A'&&(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey))return
  e.preventDefault();return startReader(d.reader,true,0,d.calendarSource,d.direction)
 }
 if(d.page)return goResults(d.page)
 if(d.item)return details(d.item)
 if(d.act)switch(d.act){
 case 'calendar':return openCalendar('auto')
 case 'clear-calendar-filters':return openCalendar(S.calendar,{clearFilters:true})
 case 'archive':return openCalendar('')
 case 'close':return closePanel()
 case 'tips':return tips()
 case 'about':return about()
 case 'credit':return credit()
 case 'retry':return refresh(true)
 case 'filter':
 if(filterOpen)syncFilters()
 setFilters(!filterOpen);return
 case 'reset':S=clean();refresh();$('#term').focus();return
 case 'cleartext':S.q='';S.scope='all';refresh();$('#term').focus();return
 case 'random':return randomRecord()
 }
 if(d.query){S={...S,calendar:'',q:d.query,scope:d.scope||'all'};return refresh(true)}
 if(d.match){S={...S,calendar:'',[d.match]:[byId(current).entry[d.match]]};return refresh(true)}
 if(d.group!==undefined){S.collection=d.group?[d.group]:collectionKeys.slice();return refresh(small())}
 if(d.type!==undefined){S.type=S.type===d.type?'all':d.type;return refresh(true)}
 if(d.story){
  S.story=d.story===S.story&&!dialog.open?'':d.story
  if(S.story&&S.order==='Featured')S.order='Oldest first'
  S.calendar=''
  return refresh(true)
 }
 if(d.remove){
  if(S.calendar)return openCalendar(S.calendar,{remove:[d.remove,d.person]})
  removeFilter(d.remove,d.person)
  return refresh(true)
 }
})

document.addEventListener('keydown',e=>{
 if(readerOn||dialog.open||e.ctrlKey||e.metaKey||e.altKey)return
 if(S.calendar){
  if(e.key==='Escape'&&!e.target.matches('select'))openCalendar('')
  return
 }
 if(e.key==='Escape'&&filterOpen){$('#filterButton').click();$('#filterButton').focus();return}
 if(e.key==='/'&&!e.target.matches('input,select,textarea')){e.preventDefault();$('#term').focus()}
})
window.addEventListener('resize',hint)


function about(){
 openPanel('About the archive',`<div class="prose"><h3>Correspondence and field records</h3>
 <p>Browse ${count(manifest.records)} records in ${collectionKeys.length} collections. ${count(counts.transcribed)} have transcriptions. Select a title to start reading. Details has the summary, archival reference and sources.</p>
 <p>Explore by story follows selected records in chronological order. Some descriptions and excerpts are editorial selections.</p>
 <p>Smith and Shufeldt correspondence uses the separate bird letter readers linked in the archive.</p></div>`)
}
function tips(){
 openPanel('Search tips',`<div class="prose"><h3>Search across collections</h3>
 <p>Combine words in any order. Use quotation marks for a phrase. A word can match the start of a longer word in the transcription index. Full-text searches cover published readings and annotations. Scans without text remain searchable by catalogue information.</p>
 <p>Use Filters to combine collections, sender, recipient, year range, language and availability. Check several names under Sender or Recipient to match any of those spellings. Place references include mentions in text and descriptions. Specimen searches use the catalogue connections identified in this archive.</p>
 <div class="actions"><button class="link" data-query="Holland" data-scope="people">Holland</button><button class="link" data-query="Chicago" data-scope="text">Chicago</button><button class="link" data-query="CM 3018" data-scope="specimen">CM 3018</button></div></div>`)
}
const cache=new Map()
function sourceLinks(r,a){
 const links=[[a.url||r.item.source_url,'Source record'],[a.persistent_url,'Persistent link'],[a.rights_url,'Reuse terms'],...(a.alternate_sources||[]).map(x=>[x.url,x.url===a.transcription_source?'Transcription source':'Additional source'])]
 return links.filter(([url])=>safeURL(url)).map(([url,label])=>ext(safeURL(url),label)).join(' ')
}
function citationFor(r){
 const a=cache.get(r.id)?.letter.archive_source||{}
 return [plainName(r)+', '+fmt(r,true),[r.collection+' collection',a.repository].filter(Boolean).join(', '),r.ref].filter(Boolean).join('. ')+'.'
}
function fieldTable(fields){
 return `<dl>${fields.filter(([,v])=>v).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>`
}
function relatedLinks(r,d){
 const rows=(d.links||[]).map(link=>{
  const reverse=link.to_letter===r.id,id=reverse?link.from_letter:link.to_letter,other=byId(id)
  const label=link.relation==='reply_to'?(reverse?'Later reply':'Replies to'):(link.relation||'Related').replaceAll('_',' ')
  const caption=other?titleFor(other):'View linked record'
  const remarks=[link.status,link.needs_rematch?'Rematch required':'',link.decision_needs_review?'Needs review':''].filter(Boolean).join(' · ')
  return `<li>${esc(label)} · ${esc(remarks)}<br>${other?`<button class="link" data-reader="${id}">${caption}</button>`:validID(id)?ext(recordLink(id,'./letters/'),caption):'Record unavailable'}
  ${(link.evidence||[]).map(e=>`<p>${esc(e.quote||'')}</p>`).join('')}</li>`
 }).join('')
 const refs=(d.unresolved||[]).map(x=>`<li>Unresolved reference · ${esc(x.reference?.description||'Unidentified document')}</li>`).join('')
 return rows||refs?`<div class="detailGroup"><h3>Links and references</h3><ul>${rows}${refs}</ul></div>`:''
}
function recordExtras(r,d){
 const l=d.letter,a=l.archive_source||{}
 const fields=Object.entries(l.metadata||{}).filter(([,v])=>v?.value).map(([k,v])=>[k.replaceAll('_',' '),esc([v.value,v.certainty].filter(Boolean).join(' · '))])
 const sources=sourceLinks(r,a)
 const reviews=[['Metadata review',l.metadata_review],['Transcription review',l.transcription_review],['Relationship review',l.relationship_review]].filter(([,v])=>v).map(([k,v])=>[k,esc(v)])
 return `${a.field_evidence?`<p>${esc(a.field_evidence)}</p>`:''}
 ${relatedLinks(r,d)}
 <section class="detailGroup"><h3>Source and rights</h3>
 ${fieldTable([['Title',esc(a.title||r.item.title)],['Repository',esc(a.repository||'')],['Series',esc(a.series||'')],['Rights',esc(a.rights||'')],['Item',esc(a.item_id||'')],['Archival ID',esc(r.id)]])}
 <div class="actions">${sources}</div>
 <details class="citation"><summary>Citation</summary>
 <p class="citeBody">${esc(citationFor(r))}<br><a target="_blank" rel="noopener" href="${recordLink(r.id)}">${recordLink(r.id)}</a></p>
 <button type="button" class="link" data-citation="${r.id}">Copy citation</button><p class="subtle" role="status"></p>
 </details></section>
 ${l.notes?.length?`<div class="detailGroup"><h3>Separate notes</h3>${l.notes.map(v=>`<p>${esc(v)}</p>`).join('')}</div>`:''}
 ${fields.length||reviews.length?`<details class="detailGroup"><summary>Metadata, evidence and reviews</summary>${fieldTable([...fields,...reviews])}<pre>${esc(JSON.stringify({metadata:l.metadata,catalogue_names:l.catalogue_names},null,2))}</pre></details>`:''}`
}
async function fetchRecord(r){
 // A result-page change drops display rows while the publication can still be cached.
 const data=cache.get(r.id) || await CMUArchive.read(r.item)
 await Promise.all(data.links.map(l=>loadId(l.from_letter===r.id?l.to_letter:l.from_letter)))
 cache.delete(r.id)
 if(cache.size>=32)cache.delete(cache.keys().next().value)
 cache.set(r.id,data)
 return data
}
async function details(id){
 const r=byId(id)
 if(!r)return
 current=id
 const summary=recordSummary(r,cache.get(id)?.letter)
 const readingThis=readerOn&&V.key===r.id
 const role=(k,name)=>r.entry[k]?`<button class="link" data-match="${k}">${esc(name||r.item[k])}</button>`:esc(name)
 const info=[['From',role('sender',r.from)],['To',role('recipient',r.to)],['Collection',esc(r.collection)],['Document type',esc(r.item.genre||r.type)],['Language',esc(r.language)],['Reference',esc(r.ref)]]
 const spec=specimenRef[id]
 const doc=`<article class="doc recordDetails">
 <h2>${name(r)}</h2><p class="dateline">${esc(fmt(r,true))} &nbsp;·&nbsp; ${esc(r.type)}</p>
 <p class="abstract" id="detailSummary"${summary?'':' hidden'}>${highlight(summary)}</p>
 <div class="openLine">${readingThis?'':readAction(r)}<span class="subtle">${readingNote(r)}</span></div>
 ${r.excerpt?`<blockquote><span class="eyebrow">Text excerpt</span><p>“${highlight(r.excerpt)}”</p></blockquote>`:''}
 ${spec?`<section class="specimen"><span class="eyebrow">${spec.label}</span><h3>${specimenLink(r.id)} · <i>${spec.species}</i></h3>
 ${id===firstID?`<p>Douglass described a single skeleton early in the dig. Carpenter identifies the first quarry skeleton, field number 1, as the museum’s <i>Apatosaurus louisae</i> holotype. That makes it a likely match for this letter.</p><p>${ext(paper,'Quarry study, p. 153 and fig. 39')} · ${ext(book,'Specimen history')}</p>`:`<p>${esc(r.item.evidence||'Specimen linked as historical context.')}</p>`}</section>`:''}
 ${fieldTable(info)}
 <div class="actions"><button class="link" data-share="${id}">Copy link</button></div>
 ${r.paths.length?`<div class="actions">${r.paths.map(key=>`<button class="link" data-story="${key}">${stories.find(t=>t[0]===key)?.[2]||''} ${I('next')}</button>`).join('')}</div>`:''}
 <div id="recordExtra" aria-live="polite">Loading source information…</div>
 </article>`
 openPanel(infoLabel(r),doc,true)
 const el=$('#recordExtra')
 try{
  const d=await fetchRecord(r)
  if(!el.isConnected)return
  const full=recordSummary(r,d.letter)
  if(full!==summary){
   const abstract=$('#detailSummary')
   abstract.innerHTML=highlight(full)
   abstract.hidden=!full
  }
  el.innerHTML=recordExtras(r,d)
 }catch{
  if(el.isConnected)el.innerHTML=`<p>Could not load record details. <button class="link" data-item="${id}">Retry</button></p>${sourceUrl(r)?ext(sourceUrl(r),'Source record'):''}`
 }
}

function nameLine(){
 const r=record()
 if(r.heading)return esc(r.heading)
 function role(label,side){
  const positions=manifest.people && r.item.bios?.[side]
  if(!positions?.length)return esc(label)
  return `<button type="button" data-bio="${esc(positions.join(','))}" aria-controls="bioTip" aria-expanded="false">${esc(label)}</button>`
 }
 return `<span>${role(r.from,0)}</span> <i>to</i> <span class="recipient">${role(r.to,1)}</span>`
}
const iconBtn=(op,sym,label,classes='ico',more='',words='')=>`<button type="button" class="miniButton ${classes}" data-v="${op}" title="${esc(label)}" aria-label="${esc(label)}" ${more}>${sym?I(sym):''}${words}</button>`

const phrasePattern=()=>new RegExp(V.query.replace(/[.*+?^$\x60{}()|[\]\\]/g,'\\$&'),'gi')
function highlightReader(str,idx){
 if(!V.query)return esc(str)
 const re=phrasePattern()
 let out='',last=0
 for(const m of str.matchAll(re)){
  out+=esc(str.slice(last,m.index))+'<mark class="found" data-n="'+idx+'">'+esc(m[0])+'</mark>'
  last=m.index+m[0].length
 }
 return out+esc(str.slice(last))
}

function textPane(i){return `<div class="paperText ${V.verbatim?'verbatim':''}" data-n="${i}" tabindex="0" role="region" aria-label="${pages()[i].text?'Transcription':'Notes'} for page ${i+1}">${contentAt(i)}</div>`}

const big=$('#largeScan')
icons.forward='M4 12h16m-7-7 7 7-7 7'
const rule='<span class="vr" aria-hidden="true"></span>'
const storyFor=r=>stories.find(st=>r.paths.includes(st[0]))
const storySet=story=>contextRows.story.filter(r=>r.paths.includes(story[0]))
const infoLabel=(r=record())=>r.letter?'Letter details':'Record details'
const titleFor=r=>esc(plainName(r))+' · '+esc(fmt(r,true))

function storyPanel(){
 const r=record(),st=storyFor(r)
 if(!st)return
 const cluster=storySet(st)
 openPanel('Explore by story',`<div class="doc">
  <span class="eyebrow">${st[1]}</span><h2 class="routeTitle">${st[2]}</h2><p class="routeDesc">${st[4]}</p>
  ${cluster.map(a=>`<section class="routeItem ${r===a?'current':''}">
    <div class="row"><time>${esc(fmt(a,true))}</time><span class="eyebrow">${a===r?'Now reading':esc(a.type)}</span></div>
    <h3>${esc(plainName(a))}</h3><p>${esc(excerpt(a.summary))}</p>
    <div class="actions">${a===r?'<button class="link" data-act="close">Back to this page</button>':readAction(a)}<button class="link" data-item="${a.id}">Details</button></div>
   </section>`).join('')}
  <div class="actions"><button class="btn" data-story="${st[0]}">Show story in archive ${I('next')}</button></div></div>`,true)
}

let contextRows
async function neighbors(r){
 const route=await CMUArchive.locate(r.id)
 if(!route||route[0]!==r.number)throw new Error('Invalid archive route')
 const [,prev,next,...near]=route
 let pool=S.calendar?calendar?.order(S.collection,calendarNumbers):visible
 if(S.calendar&&!pool)pool=await search(S,version)
 if(!S.calendar&&!pool&&simpleGroup(S)!=='')pool=filtered(S,await getFilters(),choices,counts)
 const navigation=adjacentNumbers(pool,r.number,prev,next)
 const story=storyFor(r)
 const rows=await loadRows([...navigation,...(story?counts.stories[story[0]]:near)])
 const [before,after]=rows.slice(0,navigation.length)
 const related=rows.slice(navigation.length)
 if([firstID,secondID].includes(r.id))await loadId(r.id===firstID?secondID:firstID)
 return {before,after,story:story?related:[],near:related}
}
function neighborButton(r,direction){
 const forward=direction==='next',label=forward?'Next':'Previous',icon=I(forward?'next':'prev')
 return `<button type="button" data-reader="${r?.id||''}" data-direction="${direction}" ${r?`title="${titleFor(r)}" aria-label="${label} record, ${titleFor(r)}"`:'disabled'}>${forward?label+' '+icon:icon+' '+label}</button>`
}
function recordNavigation(){
 return neighborButton(contextRows.before,'previous')+neighborButton(contextRows.after,'next')
}
function topNav(){
 return `<div class="readerTop"><nav class="rwrap" aria-label="Correspondence">
  <button data-v="return" class="back">${I('back')} <span class="backWords">Back to ${S.calendar?'calendar':'archive'}</span><span class="phoneBack">${S.calendar?'Calendar':'Archive'}</span></button>
  <div class="docNav">${recordNavigation()}</div>
 </nav></div>`
}
function hero(){
 const r=record(),count=publication().count
 const summary=recordSummary(r,publication().letter)
 return `<div class="heroRead"><div class="rwrap">
 ${hasMonth(r)?'<nav class="miniCalendar" aria-label="Browse nearby records"></nav>':''}
 <div class="intro"><div class="metaLine"><span class="collection">${esc(r.collection)}</span><time datetime="${esc(r.date)}">${esc(fmt(r,true))}</time><span><span class="docType">${esc(r.type)} &nbsp;·&nbsp; </span>${count?(count===1?'1 page':count+' pages'):'Scans at source'}</span></div>
 <h1 class="headname" tabindex="-1">${nameLine()}</h1>
 ${summary?`<p class="synopsis">${esc(summary)}</p>`:''}</div>
 </div></div>`
}
const pageLabel=(i,n)=>innerWidth<=379?(i+1)+' / '+n:'Page '+(i+1)+' of '+n
function pageNav(){
 const n=pages().length
 if(n===1)return '<div class="singleFolio"><span>Page 1<span class="onlyOne"> of 1</span></span></div>'


 return `<div role="group" aria-label="Letter pages" class="folioNav">
 ${iconBtn('prev','prev','Previous page','ico',V.idx?'':'disabled')}
 <select class="navPage" aria-label="Jump to page">${pages().map((p,i)=>`<option value="${i}" ${V.idx===i?'selected':''}>${pageLabel(i,n)}</option>`).join('')}</select>
 ${iconBtn('next','next','Next page','ico',V.idx+1===n?'disabled':'')}</div>`
}
function toolbar(){
 if(!opened.hasText&&!record().excerpt&&!specimenRef[V.key])return `<div id="stickyStrip"><div class="readerTools rwrap">${pageNav()}<span class="subtle">Scans only</span></div></div>`
 const full=opened.hasText,findLabel=full?'Find in this '+(record().letter?'letter':'document'):'Find in notes'
 return `<div id="stickyStrip"><div class="readerTools rwrap">
 ${pageNav()}
 <div class="rfind" role="search">${I('search')}<input type="search" id="inside" placeholder="${findLabel}" aria-label="${findLabel}" maxlength="100" autocomplete="off" value="${esc(V.query)}"><span class="hits" role="status"></span>
 <div class="hitControls" hidden>${iconBtn('before','up','Previous match')+iconBtn('after','down','Next match')+iconBtn('clear','close','Clear search')}</div></div>
 <div class="toolsGroup">
 ${iconBtn('find','search',findLabel,'findMobile','aria-expanded="false" aria-controls="inside"')}
 ${opened.externalScans?'':`<div class="paneChoices" role="group" aria-label="View">${[['both','Both'],['scan','Scan'],...(full?[['text','Text']]:[])].map(([op,label])=>`<button data-pane="${op}" aria-pressed="${V.pane===op}">${label}</button>`).join('')}</div>`}</div>
 </div></div>`
}
function scanTools(i,large=false){
 return `<div class="scanSettings" data-n="${i}">
 ${iconBtn('out','minus','Zoom out')+iconBtn('fit','','Reset zoom','zoomLabel','','100%')+iconBtn('in','plus','Zoom in')+rule}
 ${large?iconBtn('fit','fit','Fit page','ico','','Fit page')+iconBtn('width','wide','Fit to width','ico','','Width'):iconBtn('expand','expand','Expand scan','expandBtn','','<span class="actText">Expand</span>')}</div>`
}

const G=$('#gallery')
const closeBio=bindBiographies(G,$('#bioTip'),()=>CMUArchive.json(manifest.people))
let readerOn=false,V={key:null,idx:0,pane:'both',size:18,verbatim:false,translated:false,zoom:{},query:'',match:0}
let opened
const record=()=>byId(V.key),publication=()=>opened,pages=()=>opened.pages
function scanURL(scan){
 if(!scan||scan.status!=='ready'||!scan.path)return ''
 const parts=scan.path.split('/')
 if(parts.some(v=>!v||v==='.'||v==='..'||v.includes('\\')))return ''
 const u=new URL('scans/Correspondence/'+parts.map(encodeURIComponent).join('/'),site)
 if(scan.revision)u.searchParams.set('v',scan.revision)
 return u.href
}
function toPublication(d){
 const l=d.letter,a=l.archive_source||{}
 const raw=l.pages||[],scans=l.scans||[],byImage=new Map(raw.map(p=>[p.image_id,p]))
 const paired=scans.map(scan=>({scan,page:byImage.get(scan.image_id)}))
 const ids=new Set(scans.map(s=>s.image_id))
 for(const page of raw)if(!ids.has(page.image_id))paired.push({page})
 const pages=paired.map(({scan,page})=>{
  const imageID=scan?.image_id||page?.image_id
  const translations=(l.translations||[]).filter(t=>t.image_id===imageID&&t.text?.trim())
  const english=translations.findIndex(t=>isEnglish(t.language))
  if(english>0)translations.unshift(...translations.splice(english,1))
  return {image:scanURL(scan),status:page?.status||'',scanStatus:scan?.status||'',text:page?.text||'',annotations:page?.annotations||[],translations}
 })
 return {letter:l,source:a,count:pages.length||a.source_scan_pages||0,pages,externalScans:a.scan_access==='source',
  hasText:pages.some(p=>p.text||p.annotations.length||p.translations.length),hasScan:pages.some(p=>p.image)}
}
function imagePane(i){
 const p=pages()[i]
 if(!p.image)return `<div class="infoNote">${p.scanStatus?'Scan status · '+esc(p.scanStatus):'No matching scan is available for this page.'}</div>`
 return `<div class="imageWell" data-n="${i}" tabindex="0" aria-label="Scan, page ${i+1}. Double-click to zoom."><div class="imageStage"><img class="photo" alt="Original page ${i+1}, ${esc(fmt(record(),true))}" data-photo="${i}" draggable="false" decoding="async" loading="${i===0||big.open?'eager':'lazy'}"></div></div>`
}
function textOf(i){
 const p=pages()[i]
 return V.translated&&p.translations.length?p.translations[0].text:p.text
}
function displayText(i){
 const t=textOf(i)
 if(V.verbatim)return t
 // Reading view only. Copy and original line breaks use the unmodified page.
 const lines=t.replace(/\r\n?/g,'\n').trim().split('\n')
 const doubled=lines.length>12&&lines.filter(x=>!x.trim()).length>=lines.length*.4
 const date=/^[A-Za-z]{3,9} \d{1,2}, \d{4}\.?$/
 const greeting=/^(?:my )?dear\b/i
 let out='',prev='',blank=0
 for(const raw of lines){
  const line=raw.trim().replace(/[ \t]+/g,' ')
  if(!line){blank++;continue}
  const paragraph=blank>(doubled?1:0)||greeting.test(line)||greeting.test(prev)
    ||date.test(line)||date.test(prev)||(/^\s{3,}/.test(raw)&&prev.length>35&&/[.?!]["”]?$/.test(prev))
  if(!out)out=line
  else if(paragraph)out+='\n\n'+line
  else if(/\p{L}-$/u.test(prev)&&/^\p{Ll}/u.test(line))out=out.slice(0,-1)+line
  else if(prev.length>=50&&!/^\s/.test(raw)&&!/[A-Z]{4}/.test(prev))out+=' '+line
  else out+='\n'+line
  prev=line
  blank=0
 }
 return out
}
function renderedText(i){
 const text=displayText(i)
 if(V.verbatim)return highlightReader(text,i)
 const blocks=text.split(/\n{2,}/)
 return blocks.map((part,n)=>{
  const head=n===0&&/^Carnegie Museum,?$/i.test(part.split('\n')[0])
  const date=/^[A-Za-z]{3,9} \d{1,2}, \d{4}\.?$/.test(part)
  const inner=highlightReader(part,i)
  return `<div class="para ${head?'letterHeading':date?'dateText':''}">${head?inner.replace(/^([^\n]+)\n/,'<span class="institute">$1</span>\n'):inner}</div>`
 }).join('')
}
function contentAt(i){
 const p=pages()[i],translated=V.translated&&p.translations.length
 return `${translated?'<p class="statusLine">Translation · '+esc(p.translations[0].language)+'</p>':''}${p.status&&p.status!=='text'?`<p class="statusLine">Page status · ${esc(p.status.replaceAll('_',' '))}</p>`:''}${textOf(i)?renderedText(i):'<p class="statusLine">No transcription on this page.</p>'}${p.annotations.map(a=>`<div class="annotation"><b>${esc(a.kind||'Annotation')}</b>${highlightReader(a.text||'',i)}</div>`).join('')}${p.translations.slice(1).map(a=>`<div class="annotation"><b>Translation · ${esc(a.language)}</b>${highlightReader(a.text,i)}</div>`).join('')}`
}
function textHeading(i){
 const p=pages()[i],lang=p.translations[0]
 const language=isEnglish(lang?.language)?'English':lang?.language||'Translation'
 const current=record().language||'Original'
 const google=googleTranslatePage(p,record().entry.languages)
 return `<div class="sectHead"><div class="transLabel"><h2>Transcription${pageNum(i)}</h2>
 ${lang?`<select aria-label="Text language" class="langChoice"><option value="0" ${!V.translated?'selected':''}>${esc(current)}</option><option value="1" ${V.translated?'selected':''}>${esc(language)}</option></select>`:''}
 ${google?ext(google.href,google.searchParams.has('text')?'Google Translate':'Google Translate · paste original','inline langLink'):''}</div>
 <div class="textActions" data-n="${i}">${iconBtn('smaller','','Decrease text size','fontAdjust','','A−')+iconBtn('bigger','','Increase text size','fontAdjust','','A+')}
 ${rule+iconBtn('literal','lines','Preserve original line breaks','ico',`aria-pressed="${V.verbatim}"`)+iconBtn('copy','copy','Copy page text','ico',textOf(i)?'':'disabled','<span class="actText">Copy</span>')}</div></div>`
}
const pageNum=i=>pages().length===1?'':`<small>Page ${i+1}</small>`
function shortNotes(){
 const r=record(),id=r.id,other=byId(id===firstID?secondID:firstID)
 return `<div class="noText"><h3>${r.excerpt?'From the letter':'Record notes'}</h3>
 ${r.excerpt?`<blockquote>“${highlightReader(r.excerpt,0)}”</blockquote>`:''}
 ${specimenRef[id]?`<div class="callout">${spec1(r)}<p><i>${specimenRef[id].species}</i></p></div>`:''}
 ${other&&[firstID,secondID].includes(id)?`<div class="companion"><span class="captionLabel">24 days ${id===firstID?'later':'earlier'}</span><button data-reader="${other.id}">${esc(plainName(other))} ${I('forward')}</button><time>${esc(fmt(other,true))}</time><p>${highlightReader(excerpt(other.summary),0)}</p></div>`:''}
 <p class="subtle">No full transcription is available for this record.</p></div>`
}
function related(){
 const r=record(),st=storyFor(r)
 const saved=(cache.get(r.id)?.links||[]).filter(l=>!l.needs_rematch&&!l.decision_needs_review&&['confirmed','accepted'].includes(l.status)).map(l=>byId(l.from_letter===r.id?l.to_letter:l.from_letter)).filter(Boolean)
 const near=(st?storySet(st):saved.length?saved:contextRows.near).filter(a=>a!==r)
 if(!near.length&&!st)return ''
 const distance=a=>Math.abs(parseInt(a.sort.replaceAll('-',''),10)-parseInt(r.sort.replaceAll('-',''),10))
 near.sort((a,b)=>distance(a)-distance(b))
 const cards=near.slice(0,2).map(a=>`<button class="nextRead" data-reader="${a.id}"><time>${esc(fmt(a,true))}</time><span class="kind">${esc(a.type)}</span><strong>${esc(plainName(a))} ${I('forward')}</strong><span class="sub">${esc(excerpt(a.summary))}</span></button>`).join('')
 return `<aside class="endStory"><div class="rwrap"><div class="captionLabel">${st?(cards?'More from this story':'Explore by story'):saved.length?'Connected records':'More from this collection'}</div>
 <h2>${st?st[2]:esc(r.collection)}</h2>${cards?`<div class="relatedGrid">${cards}</div>`:''}
 ${st?`<button class="link" data-v="story">Explore the full story ${I('next')}</button>`:''}</div></aside>`
}
function scanColumn(p,i){
 return `<div class="scanPart"><div class="sectHead"><h2>Original scan${pageNum(i)}</h2>${p.image?scanTools(i):''}</div>
 <div class="scanFrame">${imagePane(i)}${p.image?`<a class="fullScan" href="${esc(p.image)}" data-analytics="correspondence-original-open" target="_blank" rel="noopener" aria-label="Open full scan of page ${i+1} in a new tab" title="Open full scan">${I('ext')}</a>`:''}</div></div>`
}
function layout(){
 const r=record(),a=opened.source,d=cache.get(r.id)
 const summaryNotes=!opened.hasText&&(r.excerpt||specimenRef[r.id])
 const both=opened.hasText||summaryNotes
 const context=opened.hasText&&specimenRef[r.id]
 return `${topNav()}${hero()}${pages().length?toolbar():''}
 <div class="rwrap">
 ${opened.externalScans||!pages().length?`<div class="refInfo"><h2>Scans at the source</h2><p>View the original pages in the holding archive.</p>${sourceLinks(r,a)}</div>`:''}
 ${context?`<div class="refInfo">${spec1(r)}</div>`:''}
 ${pages().map((p,i)=>`<section class="pair ${!both||!opened.hasText&&i?'scanOnly':''}" data-idx="${i}" aria-label="Page ${i+1}">
  ${opened.externalScans?'':scanColumn(p,i)}
  ${opened.hasText?`<div class="textPart">${textHeading(i)}${textPane(i)}</div>`:i===0&&summaryNotes?`<div class="textPart"><div class="sectHead"><h2>Reading notes</h2></div><div class="paperText notes" data-n="0">${shortNotes()}</div></div>`:''}
 </section>`).join('')}
 ${opened.letter.notes?.length?`<section class="infoNote"><h2>Separate notes</h2>${opened.letter.notes.map(n=>`<p>${esc(n)}</p>`).join('')}</section>`:''}
 ${d.links?.length||d.unresolved?.length?`<div class="refInfo">${relatedLinks(r,d)}</div>`:''}
 <div class="rEnd"><div class="letterRefs"><button data-v="info">${I('info')} ${infoLabel()}</button><button data-share="${r.id}">Copy link</button>${sourceUrl(r)?ext(sourceUrl(r),'Source record'):''}</div>
 <nav class="readerFootNav" aria-label="Letter navigation">
  ${manifest.calendar?`<button data-v="calendar">${I('date')} View on calendar</button>`:''}
  <div class="docNav">${recordNavigation()}</div>
  <button class="back" data-v="archive">${I('back')} Back to archive</button>
 </nav></div></div>
 ${related()}${$('#explorer footer').outerHTML}`
}

let bigPage=0,zoomBig=1,drag=null,noticeTimer,originButton=null,archiveScroll=0
function notifyReader(msg){
 clearTimeout(noticeTimer)
 $('#readerMessage').textContent=msg
 noticeTimer=setTimeout(()=>$('#readerMessage').textContent='',1600)
}

async function startReader(id,push=true,restore=0,calendarSource,direction){
 closeBio()
 const ticket=++openVersion
 calendar?.dismiss(true)
 let r
 try{r=await loadId(id)}catch{
  if(ticket===openVersion)openPanel('Record unavailable','Could not load the record. Please retry.')
  return
 }
 if(ticket!==openVersion)return
 if(!r){
  openPanel('Record unavailable','<div class="prose"><p>This record is absent from the current archive. Return to the archive to find another document.</p></div>')
  return
 }
 if(!readerOn&&push){
  archiveScroll=scrollY
  originButton=dialog.open?openedBy:document.activeElement
 }
 if(push)visit(!readerOn&&S.calendar?pageURL():location.href,true,{...history.state,y:readerOn?G.scrollTop:archiveScroll})
 closePanel()
 const month=hasMonth(r)?getCalendar().catch(()=>null):null
 const indicator=setTimeout(()=>{if(ticket===openVersion)notifyReader('Opening record…')},200)
 let d,context
 try{[d,context]=await Promise.all([fetchRecord(r),neighbors(r)])}
 catch{
  if(ticket===openVersion)openPanel('Record unavailable',`<div class="prose"><p>Could not load the record.</p><button class="btn" data-reader="${id}" data-calendar-source="${esc(calendarSource||'')}" data-direction="${esc(direction||'')}">Try again</button> ${sourceUrl(r)?ext(sourceUrl(r),'Source record'):''}</div>`)
  return
 }finally{clearTimeout(indicator)}
 if(ticket!==openVersion)return
 $('#readerMessage').textContent=''
 if(push)visit(pageURL(r.id),false,{archiveScroll,calendarHighlight:history.state?.calendarHighlight})
 else if(id!==r.id)visit(pageURL(r.id),true,history.state)
 contextRows=context
 opened=toPublication(d)
 readerOn=true
 Object.assign(V,{key:r.id,idx:0,pane:opened.externalScans?'text':'both',query:'',match:0,zoom:{},translated:false})
 document.body.classList.add('hasReader');$('#explorer').hidden=true
 G.hidden=false;G.dataset.pane=V.pane
 const metadata=recordMetadata(r,opened.letter)
 document.title=metadata.title
 description.content=metadata.description
 closeBio()
 G.innerHTML=layout()
 const mini=G.querySelector('.miniCalendar')
 if(mini)month.then(view=>{
  if(!mini.isConnected)return
  if(view)view.mini(mini,r.number,calendarDate(r),S.collection,S.calendar?calendarNumbers:visible?new Set(visible):null)
  else mini.innerHTML='<button data-v="calendar" class="link">Open calendar</button>'
 })
 G.scrollTop=0
 bindPhotos(G)
 G.focus({preventScroll:true})
 const query=S.q.trim().replace(/^["“]|["”]$/g,'')
 if(query&&$('.rfind')&&['text','places','all'].includes(S.scope)&&G.querySelector('.paperText')&&Array.from(G.querySelectorAll('.paperText')).some(el=>el.textContent.toLowerCase().includes(query.toLowerCase()))){
  V.query=query;$('#inside').value=query;showFind(true,false);refreshText(true)
 }
 if(restore)G.scrollTop=restore
 calendar?.screen('reader',calendarSource)
 const analytics=window.CMBirdsAnalytics
 analytics?.page('/birds/correspondence/'+r.item.collection+'/')
 analytics?.event('correspondence-letter-view')
 if(direction==='previous')analytics?.event('correspondence-letter-previous')
 if(direction==='next')analytics?.event('correspondence-letter-next')
 if(opened.hasText&&'IntersectionObserver' in window){
  const page=G.querySelector('.paperText')
  const observer=new IntersectionObserver(entries=>{
   if(!page.isConnected||entries.some(e=>e.isIntersecting)){
    observer.disconnect()
    if(page.isConnected)analytics?.event('correspondence-transcription-view')
   }
  })
  observer.observe(page)
 }
}
function backToList(){
 ++openVersion;closePanel()
 visit(pageURL(),false,{y:archiveScroll,calendarHighlight:history.state?.calendarHighlight})
 showList(archiveScroll)
 if(S.calendar)calendar?.screen('calendar')
 if(originButton?.isConnected&&originButton.closest('#explorer'))originButton.focus({preventScroll:true})
 window.CMBirdsAnalytics?.page('/birds/correspondence/')
}
function bindPhotos(root){
 root.querySelectorAll('.photo').forEach(img=>{
  const p=pages()[+img.dataset.photo]
  img.onload=()=>{if(img.isConnected)sizeWell(img.closest('.imageWell'))}
  img.onerror=()=>{
   if(!img.isConnected)return
   const well=img.closest('.imageWell')
   well.style.height='auto'
   well.innerHTML=`<div class="scanError" role="status">Scan unavailable. ${sourceUrl(record())?ext(sourceUrl(record()),'View source record'):''}</div>`
  }
  img.src=p.image
 })
 measure()
}

function sizeWell(well){
 if(!well||!well.clientWidth||!well.querySelector('img'))return
 const i=+well.dataset.n,img=well.querySelector('img'),stage=img.parentElement,large=!!well.closest('#largeScan')
 const ratio=img.naturalWidth?img.naturalHeight/img.naturalWidth:44/34
 const pad=parseFloat(getComputedStyle(stage).paddingLeft)||0
 const w=well.clientWidth-2*pad,h=well.clientHeight-2*pad
 const base=large?Math.min(w,h/ratio):w
 if(base<=0)return
 let zoom=large?zoomBig:V.zoom[i]||1
 if(zoom==='width')zoom=w/base
 if(!large){
  well.style.height=Math.floor(base*ratio)+2+'px'
  const row=well.closest('.pair')
  row.style.setProperty('--sheetH',well.style.height)
  row.style.setProperty('--pintop',Math.min(($('#stickyStrip')?.offsetHeight||0)+8,G.clientHeight-well.closest('.scanPart').offsetHeight-14)+'px')
 }
 const width=Math.floor(base*zoom)
 img.style.width=width+'px';img.style.height=Math.floor(width*ratio)+'px'
 well.classList.toggle('magnified',zoom>1.005)
 const tools=well.closest('.scanPart,#largeScan').querySelector('.scanSettings')
 tools.querySelector('.zoomLabel').textContent=Math.round(zoom*100)+'%'
 tools.querySelector('[data-v=out]').disabled=zoom<=1.001
 tools.querySelector('[data-v=in]').disabled=zoom>=5
 well.dataset.zoom=zoom
}
function measure(){
 if(!readerOn)return
 G.style.setProperty('--barH',($('#stickyStrip')?.offsetHeight||0)+'px')
 $$('#gallery .imageWell,#largeScan .imageWell').forEach(sizeWell)
}
function magnify(op,i,p){
 const well=big.open?big.querySelector('.imageWell'):G.querySelector('.imageWell[data-n="'+i+'"]')
 if(!well||!well.clientWidth||!well.querySelector('img'))return
 const img=well.querySelector('.photo'),a=img.getBoundingClientRect(),b=well.getBoundingClientRect()
 const at=p||[b.x+b.width/2,b.y+b.height/2],pos=[(at[0]-a.x)/a.width,(at[1]-a.y)/a.height]
 const prev=+well.dataset.zoom||1
 const next=op==='fit'?1:op==='width'?'width':Math.max(1,Math.min(5,prev*(op==='in'?1.4:1/1.4)))
 if(big.open)zoomBig=next;else V.zoom[i]=next
 sizeWell(well)
 const now=img.getBoundingClientRect()
 well.scrollLeft+=now.x+pos[0]*now.width-at[0]
 well.scrollTop+=now.y+pos[1]*now.height-at[1]
 if(op==='width'||op==='fit'){well.scrollTop=0;well.scrollLeft=0}
}
function larger(n){
 bigPage=Math.max(0,Math.min(n,pages().length-1));zoomBig=1
 const j=bigPage
 big.innerHTML=`<div class="modalHead"><div class="scanTitle"><h2 id="largeLabel">Original scan</h2><div class="folioNav">
 ${iconBtn('largePrev','prev','Previous scan','ico',j?'':'disabled')}<span class="pagePosition">Page ${j+1} of ${pages().length}</span>${iconBtn('largeNext','next','Next scan','ico',j+1===pages().length?'disabled':'')}</div></div>
 ${scanTools(j,true)}${iconBtn('exitLarge','close','Close expanded scan','closeBig','','Close')}</div>${imagePane(j)}`
 if(!big.open)big.showModal()
 bindPhotos(big)
 big.querySelector('.closeBig').focus({preventScroll:true})
}
big.addEventListener('close',()=>{big.innerHTML='';drag=null})
function goPair(i){
 const pair=$('.pair[data-idx="'+i+'"]')
 if(!pair)return
 V.idx=i
 G.scrollTop+=pair.getBoundingClientRect().top-G.getBoundingClientRect().top-($('#stickyStrip')?.offsetHeight||0)
 syncPage()
}
function syncPage(){
 const nav=$('#gallery .navPage')
 if(!nav)return
 nav.value=V.idx
 $('#gallery [data-v=prev]').disabled=V.idx===0
 $('#gallery [data-v=next]').disabled=V.idx===pages().length-1
}
function trackPage(){
 if(!readerOn)return
 const y=G.getBoundingClientRect().top+($('#stickyStrip')?.offsetHeight||0)+Math.min(145,G.clientHeight*.2)
 let idx=0
 $$('#gallery .pair').forEach((p,i)=>{if(p.getBoundingClientRect().top<=y)idx=i})
 if(idx!==V.idx){V.idx=idx;syncPage()}
}
G.addEventListener('scroll',trackPage,{passive:true})
function keepPlace(action){
 const section=$('.pair[data-idx="'+V.idx+'"]')
 const top=section?.getBoundingClientRect().top
 action();measure()
 if(section&&top<=($('#stickyStrip')?.offsetHeight||0)+25)G.scrollTop+=section.getBoundingClientRect().top-top
}
function pane(which){
 const prev=V.pane
 keepPlace(()=>{
  V.pane=which;G.dataset.pane=which
  $$('#gallery [data-pane]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.pane===which))
 })
 if(prev!==which&&G.scrollTop>=$('#stickyStrip').offsetTop)goPair(V.idx)
}
function refreshText(activate=false){
 $$('#gallery .paperText').forEach(el=>{
  el.innerHTML=el.classList.contains("notes")?shortNotes():contentAt(+el.dataset.n);el.classList.toggle('verbatim',V.verbatim)
 })
 $$('#gallery [data-v=literal]').forEach(b=>b.setAttribute('aria-pressed',V.verbatim))
 updateMatches(activate)
}
function showFind(on,focus=true){
 if(!$('.rfind'))return
 $('.readerTools').classList.toggle('finding',on)
 $('.findMobile').setAttribute('aria-expanded',on)
 if(on&&focus){$('#inside').focus({preventScroll:true});$('#inside').select()}
 if(!on){
  V.query='';$('#inside').value='';refreshText()
  if(small())$('.findMobile').focus({preventScroll:true})
 }
 measure()
}
function updateMatches(activate=false){
 if(!$('.rfind'))return
 const matches=$$('#gallery mark.found')
 V.match=matches.length?(V.match+matches.length)%matches.length:0
 $('.hits').textContent=V.query?(matches.length?(V.match+1)+' / '+matches.length:'No matches'):''
 $('.hitControls').hidden=!V.query
 $('.rfind [data-v=before]').disabled=$('.rfind [data-v=after]').disabled=matches.length<2
 if(!matches.length)return
 matches.forEach((m,n)=>m.classList.toggle('current',n===V.match))
 if(!activate)return
 if(V.pane==='scan')pane('both')
 const el=matches[V.match],rect=el.getBoundingClientRect()
 const bar=($('#stickyStrip')?.offsetHeight||0)
 if(rect.top<bar+20||rect.bottom>G.clientHeight-40){
  G.scrollTop+=rect.top-(bar+(G.clientHeight-bar)*.36)
 }
}
async function copyText(value,el){
 try{await navigator.clipboard.writeText(value);return true}catch{}
 const field=document.createElement('textarea')
 field.value=value;field.style.cssText='position:fixed;left:-3000px;top:0'
 const prev=document.activeElement
 ;(dialog.open?dialog:document.body).append(field)
 field.focus({preventScroll:true});field.select()
 let ok=false;try{ok=document.execCommand('copy')}catch{}
 field.remove();prev?.focus({preventScroll:true})
 if(!ok&&el){
  const range=document.createRange();range.selectNodeContents(el)
  getSelection().removeAllRanges();getSelection().addRange(range)
 }
 return ok
}
async function doOp(op,b){
 const i=+(b?.closest('[data-n]')?.dataset.n??V.idx)
 if(op==='info')return details(V.key)
 if(op==='story')return storyPanel()
 if(op==='return')return backToList()
 if(op==='archive')return S.calendar?openCalendar(''):backToList()
 if(op==='calendar'){
  const date=calendarDate(record())
  return openCalendar(date.slice(0,7)||S.calendar||'auto',{highlight:date||'other'})
 }
 if(op==='expand'){window.CMBirdsAnalytics?.event('correspondence-original-open');return larger(i)}
 if(op==='exitLarge')return big.close()
 if(op==='largePrev'||op==='largeNext')return larger(bigPage+(op==='largePrev'?-1:1))
 if(['fit','width','in','out'].includes(op))return magnify(op,i)
 if(op==='next'||op==='prev')return goPair(V.idx+(op==='next'?1:-1))
 if(op==='find')return showFind(!$('.readerTools').classList.contains('finding'))
 if(op==='clear'){showFind(false);if(!small())$('#inside').focus({preventScroll:true});return}
 if(op==='before'||op==='after'){V.match+=op==='before'?-1:1;updateMatches(true);return}
 if(op==='smaller'||op==='bigger'){
  V.size=Math.max(13,Math.min(30,V.size+(op==='smaller'?-1:1)))
  keepPlace(()=>G.style.setProperty('--typeSize',V.size+'px'))
  notifyReader('Text size '+V.size+' px');return
 }
 if(op==='literal'){
  V.verbatim=!V.verbatim;keepPlace(()=>refreshText());notifyReader(V.verbatim?'Original line breaks':'Reading text');return
 }
 if(op==='copy'){
  window.CMBirdsAnalytics?.event('correspondence-transcription-copy')
  const ok=await copyText(textOf(i),$('.paperText[data-n="'+i+'"]'))
  notifyReader(ok?'Page '+(i+1)+' copied':'Text selected. Use Copy to finish.')
 }
}

for(const root of [G,big]){
 root.addEventListener('pointerdown',e=>{
  if(e.button!==0)return
  const el=e.target.closest('.imageWell.magnified')
  if(!el)return
  drag={el,x:e.clientX,y:e.clientY,left:el.scrollLeft,top:el.scrollTop}
  el.setPointerCapture(e.pointerId);el.classList.add('drag')
 })
 root.addEventListener('pointermove',e=>{
  if(!drag)return
  const {el,x,y,left,top}=drag
  el.scrollLeft=left+x-e.clientX;el.scrollTop=top+y-e.clientY
 })
 for(const ev of ['pointerup','lostpointercapture','pointercancel'])root.addEventListener(ev,()=>{
  drag?.el.classList.remove('drag');drag=null
 })
 root.addEventListener('dblclick',e=>{
  const box=e.target.closest('.imageWell')
  if(box)magnify(+box.dataset.zoom>1.005?'fit':'in',+box.dataset.n,[e.clientX,e.clientY])
 })
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button')
 if(!b||b.disabled)return
 const d=b.dataset
 if(d.v)return doOp(d.v,b)
 if(d.pane)return pane(d.pane)
 if(d.share){
  const address=recordLink(d.share)
  if(await copyText(address,null)){
   b.textContent="Link copied"
   setTimeout(()=>b.textContent="Copy link",1700)
  }else window.prompt('Copy letter link',address)
  return
 }
 if(d.citation){
  const section=b.closest('.citation')
  const ok=await copyText(citationFor(byId(d.citation))+' '+recordLink(d.citation),section.querySelector('.citeBody'))
  section.querySelector('[role=status]').textContent=ok?'Citation copied.':'Citation selected. Use Copy to finish.'
 }
})
G.addEventListener('input',e=>{
 if(e.target.id==='inside'){
  V.query=e.target.value.trim();V.match=0;refreshText(true)
 }
})
G.addEventListener('change',e=>{
 const el=e.target
 if(el.classList.contains('navPage'))return goPair(+el.value)
 if(el.classList.contains('langChoice')){V.translated=el.value==='1'
 $$('.langChoice').forEach(choice=>choice.value=el.value)
 $$('.textActions [data-v=copy]').forEach(button=>button.disabled=!textOf(+button.parentElement.dataset.n))
 V.match=0;refreshText();measure()}
})
document.addEventListener('keydown',e=>{
 if(dialog.open||!readerOn||e.metaKey||e.altKey||e.ctrlKey)return
 if(big.open){
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
   const n=bigPage+(e.key==='ArrowRight'?1:-1)
   if(n>=0&&n<pages().length){e.preventDefault();larger(n)}
  }
  if(['+','=','-','0'].includes(e.key))magnify(e.key==='-'?'out':e.key==='0'?'fit':'in',bigPage)
  return
 }
 if(e.key==='Escape'){
  e.preventDefault()
  if(closeBio(true))return
  if(V.query||$('.readerTools')?.classList.contains('finding')||e.target.id==='inside'){
   showFind(false)
   if(!small())G.focus({preventScroll:true})
   return
  }
  if(!opened.externalScans&&V.pane!=='both')return pane('both')
  return backToList()
 }
 if(e.target.id==='inside'&&e.key==='Enter'){e.preventDefault();return doOp(e.shiftKey?'before':'after')}
 if(e.target.matches('input,textarea,select'))return
 if(e.key==='/'){e.preventDefault();return showFind(true)}
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
  if(e.target.matches('.magnified'))return
  e.preventDefault();return goPair(V.idx+(e.key==='ArrowRight'?1:-1))
 }
 if(['+','=','-','0'].includes(e.key))magnify(e.key==='-'?'out':e.key==='0'?'fit':'in',V.idx)
})
let frame=0
window.addEventListener('resize',()=>{
 cancelAnimationFrame(frame)
 frame=requestAnimationFrame(()=>{if(readerOn){$$('.navPage option').forEach((opt,i)=>opt.textContent=pageLabel(i,pages().length));if(V.query&&small())showFind(true,false);measure();trackPage()}})
})

function restore(){
 if(big.open)big.close()
 S=readURL()
 const state=history.state||{}
 archiveScroll=state.archiveScroll||0
 return refresh(false,{letter:params().get('letter'),y:state.y||0})
}
history.scrollRestoration='manual'
window.addEventListener('popstate',restore)
$('#loading').hidden=true
$('#explorer').classList.remove('pending')
await restore()
}
if (typeof module === 'object' && module.exports) {
  globalThis.CMUArchive = require('./archive-data.js');
  module.exports = {entryFor, recordMetadata, languageOptions, personLabel, nameOrder, rank, chronological, calendarDate, adjacentNumbers,
    typeCountsByCollection, sumTypeCounts};
} else start();

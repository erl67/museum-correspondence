'use strict';

const byName = new Intl.Collator('en', {sensitivity:'base', ignorePunctuation:true});
const plain = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
  .replace(/[.'’]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const initial = name => plain(name)[0].toUpperCase();

function prepare(person) {
  const forms = [person.name, ...(person.aliases || []), ...Object.values(person.groups).map(g=>g.label)];
  return {...person, forms:forms.map(plain)};
}

function selectPeople(index, group, order, query, chosen='') {
  const q = plain(query);
  const words = q.split(' ');
  const rows = [];
  for (const person of index) {
    if (chosen && person.name!==chosen) continue;
    if (group && !person.groups[group]) continue;
    if (q && !person.forms.some(form=>words.every(w=>form.includes(w)))) continue;
    const groups = group ? [group] : Object.keys(person.groups);
    const sum = key => groups.reduce((n,k)=>n+person.groups[k][key],0);
    const sent = sum('sent'), received = sum('received');
    rows.push({person, groups, sent, received, total:sent+received, uncertain:sum('uncertain')});
  }
  // A surname may also be an abbreviated catalogue heading for one member of a family.
  const exact = q && words.length>1 ? rows.filter(row=>row.person.forms.includes(q)) : [];
  const results = exact.length ? exact : rows;
  return results.sort((a,b)=>(order==='name' ? 0 : b[order]-a[order]) ||
      byName.compare(a.person.name,b.person.name));
}

function countURL(name, role, group) {
  const params = new URLSearchParams({correspondent:name, role, type:'letter', order:'Oldest first'});
  if (group) params.set('collection',group);
  return './?'+params;
}

if (typeof module === 'object' && module.exports) module.exports = {prepare,selectPeople,countURL};
else startIndex();

function element(tag, text, css) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (css) el.className = css;
  return el;
}

function link(url, text) {
  const a = element('a',text);
  a.href = url;
  return a;
}

function readingName(name) {
  const [surname,given,suffix] = name.split(', ');
  return given ? given+' '+surname+(suffix?', '+suffix:'') : name;
}

function note(row, collections) {
  const {person, groups, uncertain} = row;
  const section = element('div', '', 'note');
  const links = element('div', '', 'links');
  if (!row.total) section.append(element('p','Named in other records, with no letters in this selection.', 'meta'));
  if (person.identificationOnly || !person.bio) section.append(element('p','Identification note','meta'));
  if (person.bio) {
    for (const paragraph of person.bio.split('\n\n')) section.append(element('p',paragraph));
  }
  for (const key of groups) {
    const g = person.groups[key];
    if (!person.bio) {
      const when = g.years ? ' ('+[...new Set(g.years)].join('–')+')' : '';
      const role = g.side ? 'recipient' : 'sender';
      const other = g.partner ? (g.side?' from ':' to ')+readingName(g.partner) : '';
      const record = g.sent+g.received ? 'a letter' : 'a document';
      section.append(element('p','The '+collections[key]+' collection'+when+' lists '+g.label+
        ' as the '+role+' of '+record+other+'.'));
    }
    links.append(link('./?letter='+encodeURIComponent(g.id),collections[key]+' · '+(g.date||'Undated record')+' →'));
  }
  if (uncertain) section.append(element('p',uncertain.toLocaleString('en-US')+
    (uncertain===1?' record marks':' records mark')+' the name as supplied or uncertain.', 'meta'));
  const article = CMUArchive.wikipedia(person);
  if (article) {
    const a = link(article.url,article.label);
    a.hreflang = article.lang;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    links.prepend(a);
  }
  for (const source of person.sources || []) {
    if (source===article?.url) continue;
    const url = new URL(source);
    if (url.protocol==='https:' || url.protocol==='http:') {
      const label = url.hostname.endsWith('.wikipedia.org') && url.pathname.startsWith('/wiki/')
        ? 'Related article · '+url.pathname.slice(6).replaceAll('_',' ')
        : url.hostname.replace(/^www\./,'');
      links.append(link(url.href,label+' ↗'));
    }
  }
  section.append(links);
  return section;
}

async function startIndex() {
  const $ = selector=>document.querySelector(selector);
  const status = $('#status'), input = $('input'), sort = $('select');
  let manifest, index;
  try {
    manifest = await CMUArchive.manifest();
    if (!manifest.people) {
      status.textContent = 'No index in this edition.';
      return;
    }
    index = (await CMUArchive.json(manifest.people)).map(prepare);
  } catch {
    status.replaceChildren('Index unavailable. ',link(location.href,'Try again'));
    return;
  }
  const params = new URLSearchParams(location.search);
  const collections = manifest.collections;
  let group = Object.hasOwn(collections,params.get('collection')) ? params.get('collection') : '';
  input.value = (params.get('q')||'').slice(0,120);
  let chosen = params.has('exact') && index.some(p=>p.name===input.value) ? input.value : '';
  sort.value = ['sent','received','total'].includes(params.get('sort')) ? params.get('sort') : 'name';
  const open = new Set();
  for (const [key,label] of [['','All collections'], ...Object.entries(collections)]) {
    const b = element('button',label);
    b.dataset.group = key;
    b.onclick = ()=>{group=key;render()};
    $('#collections').append(b);
  }
  const alphabet = $('#alphabet');
  const entries = $('#entries');
  const indexTitle = document.title;
  const description = $('meta[name="description"]');
  const indexDescription = description.content;
  $('#controls').hidden = false;
  function updateTitle() {
    const expanded = entries.querySelectorAll(':scope > details[open]');
    document.title = expanded.length===1 ? 'Correspondence biography · '+expanded[0].dataset.person : indexTitle;
    const bio = expanded.length===1 && expanded[0].querySelector('.note p:not(.meta)');
    description.content = bio ? bio.textContent.slice(0,200) : indexDescription;
  }
  function render() {
    const search = input.value.trim();
    const results = selectPeople(index,group,sort.value,search,chosen);
    const unique = search && results.length===1;
    const url = new URL(location.href);
    url.search = '';
    if (group) url.searchParams.set('collection',group);
    $('#back').href = './'+url.search;
    if (search) url.searchParams.set('q',search);
    if (chosen) url.searchParams.set('exact','1');
    if (sort.value!=='name') url.searchParams.set('sort',sort.value);
    if (location.href!==url.href) history.replaceState(null,'',url);
    for (const b of $('#collections').children) b.setAttribute('aria-pressed',String(group===b.dataset.group));
    $('#clear').hidden = !input.value;
    status.textContent = results.length ? results.length.toLocaleString('en-US')+
      (results.length===1?' correspondent':' correspondents') : 'No matching names';
    [...$('.headings').children].forEach((h,i)=>h.classList.toggle('active',
      ['name','sent','received','total'][i]===sort.value));
    const first = new Map();
    const fragment = document.createDocumentFragment();
    for (const row of results) {
      const p = row.person;
      const entry = element('details');
      entry.dataset.person = p.name;
      const summary = element('summary','','columns');
      const name = element('span',p.name,'name');
      if (p.dates) name.append(' ',element('small','('+p.dates+')'));
      summary.append(name);
      for (const role of ['sent','received','total']) {
        const count = row[role].toLocaleString('en-US');
        const cell = element('span');
        if (manifest.correspondentFilters) {
          const a = link(countURL(p.name,role,group),count);
          const action = role==='total' ? 'sent or received' : role;
          const description = count+' '+(row[role]===1?'letter':'letters')+' '+action+' by '+readingName(p.name);
          a.className = 'countLink';
          a.title = 'View '+description;
          a.setAttribute('aria-label',description);
          cell.append(a);
        } else cell.textContent = count;
        summary.append(cell);
      }
      if (search && !unique) summary.onclick = event=>{
        if (event.target.closest('a')) return;
        event.preventDefault();
        choose(p.name);
      };
      entry.append(summary);
      const letter = initial(p.name);
      if (!first.has(letter)) first.set(letter,summary);
      entry.open = Boolean(unique || (!search && open.has(p.name)));
      // Keep published biographies in the document even while their details are closed.
      entry.append(note(row,collections));
      entry.ontoggle = ()=>{
        if (!entry.isConnected) return;
        if (!search) entry.open ? open.add(p.name) : open.delete(p.name);
        updateTitle();
      };
      fragment.append(entry);
    }
    entries.replaceChildren(fragment);
    updateTitle();
    alphabet.hidden = Boolean(search || sort.value!=='name');
    alphabet.replaceChildren();
    if (!alphabet.hidden) for (const letter of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ') {
      const b = element('button',letter);
      b.disabled = !first.has(letter);
      b.onclick = ()=>{
        const target = first.get(letter);
        target.focus({preventScroll:true});
        target.parentElement.scrollIntoView();
      };
      alphabet.append(b);
    }
    if (!results.length) entries.append(element('p','Try another spelling or choose All collections.'));
  }
  input.oninput = ()=>{chosen='';render()};
  sort.onchange = render;
  $('#clear').onclick = ()=>{chosen='';input.value='';render();input.focus()};
  function choose(name) {
    chosen = name;
    input.value = name;
    render();
    entries.querySelector('summary').focus({preventScroll:true});
    entries.firstElementChild.scrollIntoView({block:'start'});
  }
  $('form').onsubmit = event=>{
    event.preventDefault();
    const first = entries.querySelector('.name');
    if (first && input.value.trim()) choose(first.firstChild.textContent);
  };
  render();
}

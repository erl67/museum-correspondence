'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const directory = path.join(__dirname, '../website/correspondence');
const location = new URL('https://example.test/birds/correspondence/');
const context = vm.createContext({URL, URLSearchParams, location, document: {currentScript: {src: new URL('archive-data.js', location)}}});
vm.runInContext(fs.readFileSync(path.join(directory, 'archive-data.js'), 'utf8'), context);
vm.runInContext(fs.readFileSync(path.join(directory, 'catalogue.js'), 'utf8').replace(/start\(\);\s*$/, '{}'), context);

const {catalogueEntry, googleTranslatePage, languageOptions, filtered, pageLink, recordSummary, adjacentNumbers} = context;
const multilingual = catalogueEntry({
  collection: 'douglass', sender: 'Earl Douglass', recipient: 'W.J. Holland', date: '6 April 1909',
  genre: 'correspondence', node: 87226, scans: 3, has_text: true, languages: ['Spanish', 'English'],
});
const missing = catalogueEntry({collection: 'douglass', date: '1909', genre: 'Maps', node: 87142, scans: 1});
const defaults = {collection: ['diplodocus', 'douglass'], sender: [], recipient: [], year: 'all',
  period: 'all', type: 'all', language: 'all'};

test('public templates use one canonical strategy per page and matching Open Graph titles', () => {
  const html = fs.readFileSync(path.join(directory, 'index.html'), 'utf8');
  assert.doesNotMatch(html, /rel="canonical"/i);
  assert.equal(html.match(/src="\.\.\/assets\/discovery\.js\?v=\d+"/g).length, 1);
  assert.ok(html.includes('<link rel="describedby" href="https://cmbirds.org/llms.txt">'));
  assert.match(html, /<meta name="description" content="[^"]*CMNH/);
  assert.match(html, /<title>[^<]*Correspondence Archive/);
  assert.doesNotMatch(html, /noindex|nofollow|<div id="explorer"[^>]*hidden/i);
  const people = fs.readFileSync(path.join(directory, 'people.html'), 'utf8');
  assert.ok(people.includes('<link rel="canonical" href="https://cmbirds.org/correspondence/people.html">'));
  assert.doesNotMatch(people, /assets\/discovery\.js/);
  for (const page of [html,people]) {
    assert.doesNotMatch(page, /noindex|nofollow|noarchive/i);
    assert.deepEqual([...page.matchAll(/<meta property="og:title" content="([^"]+)">/g)].map(m=>m[1]),
      [page.match(/<title>([^<]+)<\/title>/)[1]]);
  }
});

test('named archives use indexed senders and recipients and preserve explicit searches', () => {
  const choices = {sender: [['tsmith', 'T. Smith']], recipient: [['abel', 'Abel, Louise']]};
  const state = {scope: 'all', q: 'Smith correspondence archive', year: '1909'};
  const search = changes => context.namedArchiveSearch({...state, ...changes}, choices);
  assert.deepEqual({...search({})}, {scope: 'people', q: 'Smith', year: '1909'});
  assert.equal(search({scope: 'people'}).q, 'Smith');
  assert.equal(search({q: 'Louise Abel Correspondence Archives'}).q, 'Louise Abel');
  assert.equal(search({q: 'Other correspondence archive'}).scope, 'all');
  assert.equal(search({q: 'Smith Abel correspondence archive'}).scope, 'all');
  assert.equal(search({q: '"Smith correspondence archive"'}).scope, 'all');
  assert.equal(search({q: 'Smith correspondence'}).scope, 'all');
  assert.equal(search({scope: 'text'}).q, state.q);
});

test('copied links keep the current site and only the archival ID', () => {
  const id = 'ltr_' + 'a'.repeat(32);
  for (const base of ['https://example.com/birds/', 'https://cmbirds.org/']) {
    const root = base + 'correspondence/';
    context.location = new URL(root + 'index.html?q=private&collection=carnegie#record');
    assert.equal(context.recordLink(id), root + '?letter=' + id);
    assert.equal(context.recordLink(id, './letters/'), root + 'letters/?letter=' + id);
  }
  context.location = location;
});

test('ID lookup requests one route and never needs the filter table or full catalogue', async () => {
  const id = 'ltr_' + 'a'.repeat(32);
  const retired = 'ltr_' + 'b'.repeat(32);
  const file = kind => 'data/ab/' + kind + '-ab' + '1'.repeat(62) + '.json';
  const fixture = new Map([['manifest.json', {version:2, collections:{test:'Test'}, directory:file('directory')}],
    [file('directory'), {route:{aa:file('route')},aliases:{[retired]:id},size:64,browse:[null,file('browse')]}],
    [file('route'), {[id]:[64,63,65]}], [file('browse'), [{id,file:file('pack')}]],
    [file('pack'), {[id]:{letter:{letter_id:id}}}]]);
  const requests=[];
  const local = vm.createContext({URL,document:{currentScript:{src:new URL('archive-data.js',location)}},
    fetch:async url=>{
      const key=url.href.slice(location.href.length);
      requests.push(key);
      return {ok:fixture.has(key),json:async()=>fixture.get(key)};
    }});
  vm.runInContext(fs.readFileSync(path.join(directory,'archive-data.js'),'utf8'),local);
  const api=vm.runInContext('CMUArchive',local);
  assert.equal(await api.locate('invalid'),null);
  assert.equal((await api.locate(id))[0],64);
  assert.deepEqual(await api.locate(retired), await api.locate(id));
  assert.equal(await api.locate('ltr_'+'f'.repeat(32)),null);
  assert.equal(requests.length,3);
  const [row]=await api.rows([64]);
  assert.equal((await api.read(row)).letter.letter_id,id);
  assert.equal(requests.length,5);
  assert.throws(()=>api.json('../manifest.json'),/Invalid archive asset/);
});

test('a calendar hover needs only its browse page and repeated visits share it', async () => {
  const file='data/aa/browse-'+'a'.repeat(64)+'.json';
  const requests=[];
  const local=vm.createContext({URL,document:{currentScript:{src:new URL('archive-data.js',location)}},
    fetch:async url=>{
      requests.push(url.href);
      return {ok:true,json:async()=>[{id:'A'},{id:'B'}]};
    }});
  vm.runInContext(fs.readFileSync(path.join(directory,'archive-data.js'),'utf8'),local);
  const archive=vm.runInContext('CMUArchive',local);
  const table={size:64,browse:[null,file]};
  const [[first],[second]]=await Promise.all([archive.rows([64],table),archive.rows([65],table)]);
  assert.equal(first.id,'A');
  assert.equal(second.id,'B');
  assert.equal((await archive.rows([64],table))[0],first);
  assert.deepEqual(requests,[new URL(file,location).href]);
  await assert.rejects(archive.rows([64],{size:64,browse:[null,'../manifest.json']}),/Invalid archive asset/);
});

test('letter biographies skip passing pointers, share one request and discard stale replies', async t => {
  t.mock.timers.enable({apis:['setTimeout']});
  const handlers = {};
  const element = () => ({
    children:[], style:{}, hidden:true,
    replaceChildren(...children){this.children=children},
    append(...children){this.children.push(...children)},
    contains(child){return this.children.includes(child)},
    getBoundingClientRect:()=>({left:0,top:80,bottom:120,width:300,height:200}),
    addEventListener(){}, setAttribute(){}, removeAttribute(){},
  });
  const local = vm.createContext({setTimeout,clearTimeout,URLSearchParams,innerHeight:700,window:element(),
    document:{...element(),createElement:element,documentElement:{clientWidth:360}}});
  vm.runInContext(context.bindBiographies.toString(),local);
  const tip = element();
  const root = {...element(),addEventListener(type,handler){handlers[type]=handler}};
  const name = bio => ({...element(),dataset:{bio},closest(){return this}});
  const sender = {target:name('0')}, recipient = {target:name('1')};
  const {promise,resolve} = Promise.withResolvers();
  let requests=0;
  const close = local.bindBiographies(root,tip,()=>{requests++;return promise});
  handlers.pointerover(sender);
  handlers.pointerout(sender);
  t.mock.timers.tick(500);
  assert.equal(requests,0);
  handlers.pointerover(sender);
  t.mock.timers.tick(200);
  handlers.click(recipient);
  assert.equal(requests,1);
  resolve([{name:'Sender',bio:'A'},{name:'Recipient',bio:'B'}]);
  await new Promise(done=>setImmediate(done));
  assert.equal(tip.children[0].children[0].textContent,'Recipient');
  assert.equal(tip.children[0].children[0].href,'people.html?q=Recipient&exact=1');
  assert.equal(close(),true);
  assert.equal(tip.hidden,true);
  assert.equal(close(),false);
  handlers.click(sender);
  await new Promise(done=>setImmediate(done));
  assert.equal(tip.children[0].children[0].textContent,'Sender');
  assert.equal(requests,1);
  handlers.scroll();
  assert.equal(tip.hidden,true);
});

test('calendar analytics counts visible entries and distinguishes both sources of letter opens', async t => {
  const {calendarUsage}=await import('../website/correspondence/calendar.js');
  t.mock.timers.enable({apis:['setTimeout']});
  const events=[];
  const usage=calendarUsage({event: key=>events.push(key)});
  usage.screen('reader'); // Direct record, including a calendar restored behind it.
  usage.screen('calendar');
  usage.action('full','collection-douglass');
  usage.screen('calendar'); // Changing the collection keeps the same view.
  usage.preview('full',true);
  usage.screen('reader','full');
  usage.preview('mini',true);
  usage.preview('mini',true); // Another letter on the same day.
  usage.screen('reader','mini');
  usage.action('mini','expand');
  usage.screen('calendar');
  usage.screen('archive');
  usage.screen('calendar');
  assert.deepEqual(events,[]); // Rendering never waits for the tracker.
  t.mock.timers.tick(1);
  assert.deepEqual(events,[
    'view','collection-douglass','preview','letter-open','mini-use','mini-preview',
    'mini-preview','mini-letter-open','mini-use','mini-expand','view','view'
  ].map(name=>'correspondence-calendar-'+name));
});

test('calendar analytics skips fleeting previews and combines rapid month changes', async t => {
  const {calendarUsage}=await import('../website/correspondence/calendar.js');
  t.mock.timers.enable({apis:['setTimeout']});
  const events=[];
  const usage=calendarUsage({event: key=>events.push(key)});
  usage.preview('full',false);
  t.mock.timers.tick(350);
  usage.cancelPreview();
  t.mock.timers.tick(500);
  assert.deepEqual(events,[]);
  usage.preview('full',false);
  t.mock.timers.tick(450);
  usage.confirmPreview(); // Pinning an already counted preview.
  usage.preview('full',false);
  usage.confirmPreview(); // Opening a letter before the dwell time.
  usage.confirmPreview();
  for(let i=0;i<100;i++)usage.action('full','month');
  usage.action('mini','month');
  usage.action('mini','month');
  t.mock.timers.tick(200);
  assert.deepEqual(events,['preview','preview','mini-use'].map(name=>'correspondence-calendar-'+name));
  t.mock.timers.tick(500);
  assert.deepEqual(events.slice(3),['correspondence-calendar-month','correspondence-calendar-mini-month']);
  const disabled=calendarUsage();
  disabled.screen('calendar');
  disabled.preview('mini',true);
  disabled.action('mini','month');
  t.mock.timers.tick(1000);
  assert.equal(events.length,5);
});

test('calendar day positions, navigation and month totals follow the selected collections', async () => {
  const {calendarSelection}=await import('../website/correspondence/calendar.js');
  const index={groups:['douglass','diplodocus','carnegie'],
    days:[[18991231,0,7],[19000101,1,2],[19000101,2,4],[19000101,1,10],[19080101,0,0]]};
  const all=calendarSelection(index,index.groups);
  assert.deepEqual(all.order,[7,2,4,10,0]);
  assert.deepEqual(all.dates.get('1900-01-01').map(r=>r.key),['diplodocus','carnegie','diplodocus']);
  assert.equal(all.best,1900*12);
  assert.equal(all.totals.get(all.best).groups.get('diplodocus'),2);
  assert.equal(all.hi-all.lo,97);
  const subset=calendarSelection(index,['douglass','carnegie']);
  assert.deepEqual(subset.order,[7,4,0]);
  assert.deepEqual(subset.dates.get('1900-01-01'),[{key:'carnegie',number:4}]);
  assert.equal(calendarSelection(index,[]).dates.size,0);
  const only=calendarSelection(index,['diplodocus']);
  assert.equal(only.lo,only.hi);
  assert.deepEqual(only.order,[2,10]);
  const matched=calendarSelection(index,['diplodocus','carnegie'],new Set([0,4,10]));
  assert.deepEqual(matched.order,[4,10]);
  assert.equal(matched.totals.get(matched.best).count,2);
  assert.equal(calendarSelection(index,index.groups,new Set()).order.length,0);
});

test('month-only and other calendar dates remain browsable within the current selection', async () => {
  const {calendarSelection}=await import('../website/correspondence/calendar.js');
  const index={groups:['diplodocus','douglass'], days:[[19280316,0,1],[19280401,1,4]],
    monthOnly:[[192803,0,2],[192803,1,5]], otherDates:[[0,3],[1,6]]};
  const all=calendarSelection(index,index.groups);
  assert.deepEqual(all.order,[1,2,5,4,3,6]);
  assert.equal(all.dated,4);
  assert.equal(all.totals.get(1928*12+2).count,3);
  const subset=calendarSelection(index,index.groups,new Set([2,3]));
  assert.deepEqual(subset.order,[2,3]);
  assert.deepEqual(subset.dates.get('1928-03'),[{key:'diplodocus',number:2}]);
  assert.deepEqual(subset.dates.get('other'),[{key:'diplodocus',number:3}]);
  assert.equal(subset.other,1);
  assert.equal(subset.dates.has('1928-03-01'),false);
});

test('record navigation stays inside the results even from a related record outside them', () => {
  const adjacent = (pool, record) => Array.from(adjacentNumbers(pool, record, 8, 9));
  assert.deepEqual(adjacent([1,3,5],3),[1,5]);
  assert.deepEqual(adjacent([1,3,5],12),[5,1]);
  assert.deepEqual(adjacent([],12),[]);
  assert.deepEqual(adjacent([12],12),[]);
  assert.deepEqual(adjacent(null,12),[8,9]);
});

test('correspondent links filter by role across aliases, excluding telegrams and other documents', () => {
  const {countURL} = require('../website/correspondence/people.js');
  const name = 'Scott, James B.';
  const index = {groups:defaults.collection,types:['letters','reports'],
    orders:{'Oldest first':[1,2,3,4,0]},correspondents:{[name]:[[2,0,3],[1,4]]},
    numbers:[[0,0,'1909',0,1,[],2],[1,0,'1890',1,0,[],2],[0,0,'1899',2,1,[],3],
      [0,0,'1901',0,1,[],6],[1,1,'1908',1,0,[],2]]};
  const choices = {sender:[],recipient:[],language:[]};
  for (const [role,expected] of [['sent',[2,0]],['received',[1]],['total',[1,2,0]]]) {
    const params = new URL(countURL(name,role,''),location).searchParams;
    const state = {...defaults,correspondent:context.readCorrespondent(params),
      order:params.get('order'),type:params.get('type')};
    const check = extra=>filtered({...state,...extra},index,choices,{});
    assert.deepEqual(check(),expected);
    assert.deepEqual(check({collection:['douglass']}),expected.filter(n=>n===1));
    assert.deepEqual(check({year:'1899'}),expected.filter(n=>n===2));
    assert.deepEqual(check({correspondent:null}),[1,2,0]);
    assert.deepEqual(check({correspondent:null,type:'letters'}),[1,2,3,0]);
    assert.deepEqual(context.readCorrespondent(pageLink(state,2).searchParams),state.correspondent);
  }
  assert.equal(context.readCorrespondent(new URLSearchParams({correspondent:name,role:'invalid'})),null);
});

test('language choices are alphabetical and no language is required by default', () => {
  assert.deepEqual(Array.from(languageOptions([multilingual, missing]), option => Array.from(option)), [
    ['english', 'English'], ['spanish', 'Spanish'],
  ]);
  assert.deepEqual(Array.from(missing.languages), []);
});

test('transcriptions with external scans match both applicable availability filters', () => {
  const index = {groups:['carnegie'],types:['letters'],orders:{Featured:[0,1,2,3]},
    numbers:[0,1,2,3].map(flags=>[0,0,'1907',-1,-1,[],flags])};
  const check = view=>filtered({...defaults,collection:['carnegie'],order:'Featured',view,start:'all',end:'all'},
    index,{language:[]},{});
  assert.deepEqual(check('text'), [1,3]);
  assert.deepEqual(check('source'), [0,1]);
  assert.deepEqual(check('scans'), [2]);
});

test('compact filters combine availability, language, people and year and survive pagination', () => {
  const filters = {collection:['douglass'],sender:['earldouglass'],recipient:['wjholland'],
    year:'1909',period:'all',type:'letters',language:'spanish',view:'text',q:'excavation',
    order:'Featured',start:'all',end:'all'};
  const index = {groups:['douglass'],types:['letters'],numbers:[[0,0,'1909',0,0,[0,1],3],[0,0,'1909',0,0,[],2]],
    orders:{Featured:[0,1]}};
  const choices = {sender:[['earldouglass']],recipient:[['wjholland']],language:[['spanish'],['english']]};
  const check = extra=>filtered({...filters,...extra},index,choices,{});
  assert.deepEqual(check({}),[0]);
  assert.deepEqual(check({view:'scans'}),[]);
  assert.deepEqual(check({year:'1900'}),[]);
  assert.deepEqual(check({view:'all',language:'all'}),[0,1]);
  assert.deepEqual(check({language:'english'}),[0]);
  const params = pageLink(filters, 2).searchParams;
  assert.equal(params.get('language'), 'spanish');
  assert.equal(params.get('view'), 'text');
  assert.equal(params.get('q'), 'excavation');
  assert.equal(params.get('page'), '2');
  assert.equal(pageLink(defaults, 1).searchParams.get('language'), null);
});

test('collection type totals match the browse filters for single, combined and empty selections', () => {
  const {typeCountsByCollection, sumTypeCounts} = require(path.join(directory, 'catalogue.js'));
  const index = {
    groups: ['diplodocus', 'douglass', 'carnegie'], types: ['letters', 'reports', 'visual'],
    numbers: [
      [0, 0, '1907', 0, 0, [], 3], [0, 0, '1907', 0, 0, [], 7], [0, 2, '1908', 0, 0, [], 3],
      [1, 0, '1909', 0, 0, [], 3], [1, 1, '1909', 0, 0, [], 3], [1, 1, '1910', 0, 0, [], 7],
      [2, 0, '1911', 0, 0, [], 3],
    ],
    orders: {Featured: [0, 1, 2, 3, 4, 5, 6]},
  };
  const choices = {sender: [], recipient: [], language: []};
  const totals = typeCountsByCollection(index);
  assert.deepEqual(totals.diplodocus, {letters: 2, letter: 1, telegrams: 1, visual: 1});
  assert.deepEqual(sumTypeCounts(totals, ['diplodocus', 'douglass']),
    {letters: 3, letter: 2, telegrams: 2, visual: 1, reports: 2});
  for (const collection of [[], ['douglass'], ['diplodocus', 'carnegie'], index.groups]) {
    const expected = sumTypeCounts(totals, collection);
    for (const type of ['letters', 'letter', 'telegrams', 'reports', 'visual', 'business']) {
      const state = {...defaults, collection, order: 'Featured', type};
      assert.equal(filtered(state, index, choices, {}).length, expected[type] || 0);
    }
  }
});

test('collection and type counts keep the other filters across the full results', () => {
  const index = {
    groups: defaults.collection, types: ['letters', 'reports'],
    numbers: [
      [0, 0, '1909', 0, 0, [], 3], [0, 0, '1909', 0, 0, [], 7], [0, 1, '1909', 0, 0, [], 3],
      [0, 1, '1909', 1, 0, [], 3], [0, 0, '1910', 0, 0, [], 3], [1, 0, '1909', 0, 0, [], 3],
    ],
    orders: {Featured: [0, 1, 2, 3, 4, 5]},
  };
  const choices = {sender: [['wjholland'], ['earldouglass']], recipient: [], language: []};
  const state = {...defaults, collection: ['diplodocus'], sender: ['wjholland'], year: '1909', order: 'Featured'};
  const matches = filtered({...state, collection: index.groups}, index, choices, {});
  const check = changes => context.resultsWithCounts(matches, index, {...state, ...changes});
  const reports = check({type: 'reports'});
  assert.deepEqual(Array.from(reports.numbers), [2]);
  assert.deepEqual({...reports.typeCounts}, {letters: 2, letter: 1, telegrams: 1, reports: 1});
  assert.deepEqual({...reports.collectionCounts}, {'': 1, diplodocus: 1, douglass: 0});

  const letters = check({type: 'letter', collection: ['douglass']});
  assert.deepEqual(Array.from(letters.numbers), [5]);
  assert.deepEqual({...letters.typeCounts}, {letters: 1, letter: 1});
  assert.deepEqual({...letters.collectionCounts}, {'': 2, diplodocus: 1, douglass: 1});
  const combined = check({type: 'letters', collection: index.groups});
  assert.deepEqual(Array.from(combined.numbers), [0, 1, 5]);
  assert.deepEqual({...combined.collectionCounts}, {'': 3, diplodocus: 2, douglass: 1});

  const empty = check({type: 'visual'});
  assert.equal(empty.numbers.length, 0);
  assert.deepEqual({...empty.typeCounts}, {...reports.typeCounts});
  assert.deepEqual({...empty.collectionCounts}, {'': 0, diplodocus: 0, douglass: 0});
  const none = check({collection: []});
  assert.equal(none.numbers.length, 0);
  assert.deepEqual({...none.typeCounts}, {});
  assert.deepEqual({...none.collectionCounts}, {'': 4, diplodocus: 3, douglass: 1});
});

test('name filters match any checked value per role and preserve selections in links', () => {
  const choices = {
    sender: [['wjholland','Holland, W.J.'], ['williamjholland','Holland, William J.'], ['carrieholland','Holland, Carrie']],
    recipient: [['earldouglass','Douglass, Earl'], ['andrewcarnegie','Carnegie, Andrew'], ['williamreed','Reed, William']],
    language: [],
  };
  const numbers = [[0,0,'1909',0,0,[],3], [0,0,'1909',1,1,[],3], [0,0,'1909',0,2,[],3],
    [0,0,'1909',2,0,[],3], [0,0,'1909',-1,-1,[],3]];
  const index = {groups:defaults.collection,types:['letters'],numbers,orders:{Featured:[0,1,2,3,4]}};
  const state = {...defaults,sender:['wjholland','williamjholland'],recipient:['earldouglass','andrewcarnegie'],order:'Featured'};
  const check = extra => filtered({...state,...extra},index,choices,{});
  assert.deepEqual(check(),[0,1]);
  assert.deepEqual(check({recipient:[]}),[0,1,2]);
  assert.deepEqual(check({sender:[]}),[0,1,3]);
  assert.deepEqual(check({sender:[],recipient:[]}),[0,1,2,3,4]);

  const params = pageLink(state,2).searchParams;
  for (const role of ['sender','recipient']) {
    assert.deepEqual(params.getAll(role),state[role]);
    assert.deepEqual(Array.from(context.readNameFilter(params,role,new Map(choices[role]))),state[role]);
  }
  const legacy = new URLSearchParams({sender:'W. J. Holland'});
  assert.deepEqual(Array.from(context.readNameFilter(legacy,'sender',new Map(choices.sender))),['wjholland']);
  legacy.append('sender','wjholland');
  legacy.append('sender','unknown');
  assert.deepEqual(Array.from(context.readNameFilter(legacy,'sender',new Map(choices.sender))),['wjholland']);
});

test('Google Translate uses the original page text and line breaks with or without a saved translation', () => {
  const page = {status: 'text', text: 'Grüße & „Quarry A“\nCM 0084', translations: []};
  const url = googleTranslatePage(page, ['German']);
  assert.equal(url.origin, 'https://translate.google.com');
  assert.equal(url.searchParams.get('sl'), 'auto');
  assert.equal(url.searchParams.get('tl'), 'en');
  assert.equal(url.searchParams.get('op'), 'translate');
  assert.equal(url.searchParams.get('text'), page.text);

  for (const language of ['en', 'en-GB', 'English']) {
    const withTranslation = {...page, translations: [{language, text: 'Greetings. CM 0084.'}]};
    assert.equal(googleTranslatePage(withTranslation, ['German']).href, url.href);
  }
  for (const languages of [['English', 'German'], ['German', 'English'], ['German', 'French'], ['unknown', 'German']]) {
    assert.equal(googleTranslatePage(page, languages).href, url.href);
  }
  for (const languages of [[], ['unknown'], ['English'], ['en-US'], ['English', 'unknown'], ['English', 'en-GB']]) {
    assert.equal(googleTranslatePage(page, languages), null);
  }
  assert.equal(googleTranslatePage({...page, text: ''}, ['German']), null);
  assert.equal(googleTranslatePage({...page, status: 'illegible', text: '[illegible]'}, ['German']), null);
  assert.equal(googleTranslatePage({...page, status: 'blank', text: '[blank]'}, ['German']), null);
});

test('long page text can be pasted in Google Translate without sending an oversized URL', () => {
  for (const text of ['a'.repeat(5001), 'é'.repeat(2000)]) {
    const url = googleTranslatePage({status: 'text', text, translations: []}, ['French']);
    assert.equal(url.searchParams.get('tl'), 'en');
    assert.equal(url.searchParams.has('text'), false);
  }
});

test('the full record summary replaces the browse preview and catalogue title', () => {
  const title = 'Correspondence -- Earl Douglass to W. J. Holland';
  const summary = 'The letter describes the progress of the excavation. '.repeat(9).trim();
  const record = {item: {title}, summary: summary.slice(0, 360)};

  assert.equal(recordSummary(record, {summary}), summary);
  assert.equal(recordSummary(record), record.summary);
  assert.equal(recordSummary(record, {summary: title}), record.summary);
  assert.equal(recordSummary(record, {summary: 'Full title', archive_source: {title: 'Full title'}}), record.summary);
});

test('the selected editorial summary takes precedence over the saved summary', () => {
  const record = {editorialSummary: 'An editorial summary.', summary: 'Browse description.'};
  assert.equal(recordSummary(record, {summary: 'A summary in the record.'}), record.editorialSummary);
});

test('the public description distinguishes separate copies with the same summary and date', () => {
  const letter = {summary:'Thanks for sending the article.'};
  const record = {collection:'Andrew Carnegie',item:{node:'123',date:'11 May 1912',display_title:'Carnegie → Beatty'}};
  const original = context.recordMetadata(record,letter);
  const copy = context.recordMetadata({...record,item:{...record.item,node:'234',display_title:'Carnegie → Beatty (copy)'}},letter);
  assert.match(original.title,/Carnegie → Beatty · 11 May 1912 · Andrew Carnegie correspondence · 123/);
  assert.match(original.description,/Thanks for sending the article/);
  assert.match(copy.description,/\(copy\)/);
  assert.notEqual(original.title,copy.title);
  assert.notEqual(original.description,copy.description);
});

test('an explicit collection deep link is preserved', () => {
  const local = context;
  vm.runInContext('collectionKeys = ["diplodocus", "douglass", "carnegie", "additional"]', local);
  assert.equal(local.pageLink({...defaults, collection: ['carnegie']}, 2).searchParams.get('collection'), 'carnegie');
});

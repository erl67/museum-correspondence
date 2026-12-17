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

const {catalogueEntry, googleTranslatePage, languageOptions, filtered, pageLink, recordSummary} = context;
const multilingual = catalogueEntry({
  collection: 'douglass', sender: 'Earl Douglass', recipient: 'W.J. Holland', date: '6 April 1909',
  genre: 'correspondence', node: 87226, scans: 3, has_text: true, languages: ['Spanish', 'English'],
});
const missing = catalogueEntry({collection: 'douglass', date: '1909', genre: 'Maps', node: 87142, scans: 1});
const defaults = {collection: ['diplodocus', 'douglass'], sender: 'all', recipient: 'all', year: 'all',
  period: 'all', type: 'all', language: 'all'};

test('copied links keep the current site and only the archival ID', () => {
  const id = 'ltr_' + 'a'.repeat(32);
  for (const base of ['https://ericlaslo.com/birds/', 'https://cmbirds.org/']) {
    const root = base + 'correspondence/';
    context.location = new URL(root + 'index.html?q=private&collection=carnegie#record');
    assert.equal(context.recordLink(id), root + '?letter=' + id);
    assert.equal(context.recordLink(id, './letters/'), root + 'letters/?letter=' + id);
  }
  context.location = location;
});

test('ID lookup requests one route and never needs the filter table or full catalogue', async () => {
  const id = 'ltr_' + 'a'.repeat(32);
  const file = kind => 'data/ab/' + kind + '-ab' + '1'.repeat(62) + '.json';
  const fixture = new Map([['manifest.json', {version:2, collections:{test:'Test'}, directory:file('directory')}],
    [file('directory'), {route:{aa:file('route')},size:64,browse:[null,file('browse')]}],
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
  assert.equal(await api.locate('ltr_'+'f'.repeat(32)),null);
  assert.equal(requests.length,3);
  const [row]=await api.rows([64]);
  assert.equal((await api.read(row)).letter.letter_id,id);
  assert.equal(requests.length,5);
  assert.throws(()=>api.json('../manifest.json'),/Invalid archive asset/);
});

test('language choices are alphabetical and no language is required by default', () => {
  assert.deepEqual(Array.from(languageOptions([multilingual, missing]), option => Array.from(option)), [
    ['english', 'English'], ['spanish', 'Spanish'],
  ]);
  assert.deepEqual(Array.from(missing.languages), []);
});

test('compact filters combine availability, language, people and year and survive pagination', () => {
  const filters = {collection:['douglass'],sender:'earldouglass',recipient:'wjholland',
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
  for (const languages of [[], ['unknown'], ['English'], ['en-US'], ['English', 'German']]) {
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

test('an explicit collection deep link is preserved', () => {
  const local = context;
  vm.runInContext('collectionKeys = ["diplodocus", "douglass", "carnegie", "additional"]', local);
  assert.equal(local.pageLink({...defaults, collection: ['carnegie']}, 2).searchParams.get('collection'), 'carnegie');
});

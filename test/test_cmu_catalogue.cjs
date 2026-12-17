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
vm.runInContext(fs.readFileSync(path.join(directory, 'catalogue.js'), 'utf8').replace(/start\(\);\s*$/, ''), context);

const {catalogueEntry, googleTranslatePage, languageOptions, matches, pageLink, recordSummary} = context;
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

test('an old arbitrary-ID bookmark only leaves the folder reader for a published archive ID', async () => {
  const id = 'ltr_' + 'a'.repeat(32);
  for (const base of ['https://ericlaslo.com/birds/', 'https://cmbirds.org/']) {
    for (const published of [false, true]) {
      const root = base + 'correspondence/';
      const suffix = '?letter=' + id + '&collection=douglass#record';
      const location = new URL(root + 'letters/' + suffix);
      const redirects = [];
      location.replace = url => redirects.push(url.href);
      const file = 'data/list-' + '1'.repeat(64) + '.json';
      const fixture = new Map([[root + 'manifest.json', {version: 1, indexes: {douglass: file}, records: 1}],
        [root + file, [{id: published ? id : 'other'}]]]);
      const env = {URL, URLSearchParams, location, window: {},
        document: {currentScript: {src: root + 'archive-data.js'}, getElementById: () => ({})},
        fetch: async url => ({ok: fixture.has(url.href), json: async () => fixture.get(url.href)})};
      vm.runInNewContext(fs.readFileSync(path.join(directory, 'archive-data.js'), 'utf8'), env);
      await new Promise(resolve => setImmediate(resolve));
      assert.deepEqual(redirects, published ? [root + suffix] : []);
    }
  }
});

test('language choices are alphabetical and no language is required by default', () => {
  assert.deepEqual(Array.from(languageOptions([multilingual, missing]), option => Array.from(option)), [
    ['english', 'English'], ['spanish', 'Spanish'],
  ]);
  for (const entry of [multilingual, missing]) assert(matches(entry, defaults, [], new Map()));
  for (const language of ['english', 'spanish']) {
    assert(matches(multilingual, {...defaults, language}, [], new Map()));
    assert(!matches(missing, {...defaults, language}, [], new Map()));
  }
});

test('language combines with existing filters and survives pagination', () => {
  const filters = {collection: ['douglass'], sender: 'earldouglass', recipient: 'wjholland',
    year: '1909', period: 'all', type: 'letters', language: 'spanish', view: 'text', q: 'excavation'};
  const postings = new Map([['excavation', new Set([87226])]]);
  assert(matches(multilingual, filters, ['excavation'], postings));
  assert(!matches(multilingual, {...filters, view: 'scans'}, ['excavation'], postings));
  assert(!matches(multilingual, {...filters, year: '1900'}, ['excavation'], postings));
  assert(!matches(multilingual, filters, ['excavation'], new Map()));
  assert(!matches(multilingual, defaults, ['spanish'], new Map()));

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

test('random records require a transcript and exclude the current record', () => {
  const randomRecord = vm.runInContext('CMUArchive.randomRecord', context);
  const scanOnly = {id: 'scan', has_text: false};
  const transcribed = {id: 'transcribed', has_text: true};
  const current = {id: 'current', has_text: true};
  assert.equal(randomRecord([scanOnly, transcribed]), transcribed);
  assert.equal(randomRecord([scanOnly, current, transcribed], current.id), transcribed);
  assert.equal(randomRecord([scanOnly, transcribed], transcribed.id), undefined);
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

test('the shared catalogue reads collection labels and retains an explicit collection deep link', async () => {
  const lists = {diplodocus: 'a', douglass: 'b', carnegie: 'c', additional: 'd'};
  const manifest = {
    version: 1, records: 4, terms: {},
    collections: {diplodocus: 'Diplodocus', douglass: 'Earl Douglass', carnegie: 'Andrew Carnegie', additional: 'Example'},
    indexes: Object.fromEntries(Object.entries(lists).map(([name, digit]) =>
      [name, 'data/list-' + digit.repeat(64) + '.json'])),
  };
  const local = vm.createContext({
    URL, location, document: {currentScript: {src: new URL('archive-data.js', location)}},
    fetch: async url => ({
      ok: true,
      json: async () => url.pathname.endsWith('manifest.json') ? manifest :
        [{collection: Object.keys(lists).find(key => url.pathname.endsWith(lists[key].repeat(64) + '.json'))}],
    }),
  });
  vm.runInContext(fs.readFileSync(path.join(directory, 'archive-data.js'), 'utf8'), local);
  vm.runInContext(fs.readFileSync(path.join(directory, 'catalogue.js'), 'utf8').replace(/start\(\);\s*$/, ''), local);
  const labels = await vm.runInContext('CMUArchive.collections()', local);
  const records = await vm.runInContext('CMUArchive.records()', local);
  assert.equal(labels.carnegie, 'Andrew Carnegie');
  assert.equal(labels.additional, 'Example');
  assert.equal(records.length, 4);
  assert(records.some(row => row.collection === 'carnegie'));
  vm.runInContext('collectionKeys = ["diplodocus", "douglass", "carnegie", "additional"]', local);
  assert.equal(local.pageLink({...defaults, collection: ['carnegie']}, 2).searchParams.get('collection'), 'carnegie');
});

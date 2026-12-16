'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const directory = path.join(__dirname, '../website/letter-reader/diplodocus-and-earl-douglass');
const location = new URL('https://example.test/birds/letter-reader/diplodocus-and-earl-douglass/');
const context = vm.createContext({URL, location, document: {currentScript: {src: new URL('archive-data.js', location)}}});
vm.runInContext(fs.readFileSync(path.join(directory, 'archive-data.js'), 'utf8'), context);
vm.runInContext(fs.readFileSync(path.join(directory, 'catalogue.js'), 'utf8').replace(/start\(\);\s*$/, ''), context);

const {catalogueEntry, languageOptions, matches, pageLink} = context;
const multilingual = catalogueEntry({
  collection: 'douglass', sender: 'Earl Douglass', recipient: 'W.J. Holland', date: '6 April 1909',
  genre: 'correspondence', node: 87226, scans: 3, has_text: true, languages: ['Spanish', 'English'],
});
const missing = catalogueEntry({collection: 'douglass', date: '1909', genre: 'Maps', node: 87142, scans: 1});
const defaults = {collection: ['diplodocus', 'douglass'], sender: 'all', recipient: 'all', year: 'all',
  period: 'all', type: 'all', language: 'all'};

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

test('random records require a transcript and exclude the current record', () => {
  const randomRecord = vm.runInContext('CMUArchive.randomRecord', context);
  const scanOnly = {id: 'scan', has_text: false};
  const transcribed = {id: 'transcribed', has_text: true};
  const current = {id: 'current', has_text: true};
  assert.equal(randomRecord([scanOnly, transcribed]), transcribed);
  assert.equal(randomRecord([scanOnly, current, transcribed], current.id), transcribed);
  assert.equal(randomRecord([scanOnly, transcribed], transcribed.id), undefined);
});

'use strict';

// Use the reader's own date, name, document and editorial rules at publication time.
const fs = require('node:fs');
const {entryFor, languageOptions, personLabel, nameOrder, rank, chronological, calendarDate, typeCountsByCollection, sumTypeCounts} =
  require('../website/correspondence/catalogue.js');
const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const fields = fs.openSync(process.argv[3], 'w');
const rows = input.rows.map((row, i) => {
  const r = entryFor(row, input.collections);
  fs.writeSync(fields, JSON.stringify(r.fields) + '\n');
  const {year, sender, recipient, type, languages} = r.entry;
  return {i, id:r.id, item:row, year, sender, recipient, type, languages, telegram:r.type === 'Telegram',
    letter:r.letter, sort:r.sort, person:r.from || r.heading, paths:r.paths};
});
fs.closeSync(fields);
const choices = {language:languageOptions(rows)};
for (const role of ['sender','recipient']) {
  const people = new Map(rows.filter(r=>r[role]).map(r=>[r[role], personLabel(r.item[role])]));
  if (people.has('earldouglass')) people.set('earldouglass', 'Douglass, Earl');
  choices[role] = [...people].sort((a,b)=>nameOrder.compare(a[1], b[1]));
}
choices.years = [...new Set(rows.map(r=>r.year).filter(Boolean))].sort();
const options = key => new Map(choices[key].map(([value], i)=>[value,i]));
const sender = options('sender'), recipient = options('recipient'), language = options('language');
const groups = Object.keys(input.collections);
const types = [...new Set(rows.map(r=>r.type))];
const numbers = rows.map(r=>[groups.indexOf(r.item.collection), types.indexOf(r.type), r.year || '',
  sender.get(r.sender) ?? -1, recipient.get(r.recipient) ?? -1, r.languages.map(k=>language.get(k)),
  (r.item.has_text ? 1 : 0) | (r.item.scans ? 2 : 0) | (r.telegram ? 4 : 0)]);
const sort = compare => rows.slice().sort(compare).map(r=>r.i);
const orders = {
  Featured: sort((a,b)=>rank(a)-rank(b)||chronological(a,b)),
  'By sender': sort((a,b)=>nameOrder.compare(a.person,b.person)||chronological(a,b)),
  'Oldest first': sort(chronological),
  'Newest first': sort((a,b)=>Number(!a.item.date)-Number(!b.item.date)||chronological(b,a))
};
const typesByCollection = typeCountsByCollection({groups,types,numbers});
const counts = {collections:{},letters:{},types:sumTypeCounts(typesByCollection,groups),typesByCollection,stories:{}};
for (const r of rows) {
  const key = r.item.collection;
  counts.collections[key] = (counts.collections[key] || 0) + 1;
  counts.letters[key] = (counts.letters[key] || 0) + Number(r.type === 'letters');
}
// Positions are local to this manifest. Previews and links use the original browse rows.
const calendar = {groups, days:[], monthOnly:[], otherDates:[]};
const calendarYears = {};
for (const i of orders['Oldest first']) {
  for (const story of rows[i].paths) (counts.stories[story] ??= []).push(i);
  const r = rows[i];
  const date = calendarDate(r), group = numbers[i][0];
  if (!date) {
    calendar.otherDates.push([group,i]);
    continue;
  }
  const bucket = date.length===10 ? calendar.days : calendar.monthOnly;
  bucket.push([Number(date.replaceAll('-','')),group,i]);
  const year = Number(date.slice(0,4));
  const years = calendarYears[r.item.collection] ??= [year,year];
  years[0] = Math.min(years[0],year);
  years[1] = Math.max(years[1],year);
}
calendar.monthOnly.sort((a,b)=>a[0]-b[0]);
// Only the nearest two transcribed records in each collection appear in the reader.
// Keep three candidates per date so the selected letter can be excluded.
const near = [];
for (const key of groups) {
  const members = rows.filter(r=>r.item.collection===key);
  const dates = new Map();
  const date = r => Number(r.sort.replaceAll('-',''));
  for (const r of members) if (r.item.has_text) {
    const d = date(r);
    if (!dates.has(d)) dates.set(d,[]);
    if (dates.get(d).length < 3) dates.get(d).push(r);
  }
  const keys = [...dates.keys()].sort((a,b)=>a-b);
  for (const r of members) {
    let low = 0, high = keys.length;
    const target = date(r);
    while (low < high) {
      const mid = (low + high) >>> 1;
      if (keys[mid] < target) low = mid + 1;
      else high = mid;
    }
    near[r.i] = keys.slice(Math.max(0,low-2),low+3).flatMap(d=>dates.get(d)).filter(a=>a!==r)
      .sort((a,b)=>Math.abs(date(a)-target)-Math.abs(date(b)-target)||a.i-b.i).slice(0,2).map(a=>a.i);
  }
}
const random = rows.filter(r=>r.letter && r.item.has_text).map(r=>r.i);
fs.writeFileSync(process.argv[4], JSON.stringify({choices,counts,near,random,calendar,calendarYears,
  filters:{groups,types,numbers,orders}}));

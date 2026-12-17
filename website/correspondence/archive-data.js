'use strict';

const CMUArchive = (() => {
  const root = new URL('./', document.currentScript.src);
  const cached = new Map();
  let index;

  function json(path, stable = false) {
    if (!stable && !/^data\/(list|record|terms)-[a-f0-9]{64}\.json$/.test(path)) {
      throw new Error('Invalid archive asset');
    }
    if (!cached.has(path)) {
      cached.set(path, fetch(new URL(path, root), {cache: stable ? 'no-cache' : 'force-cache'})
        .then(response => {
          if (!response.ok) throw new Error('Archive data unavailable');
          return response.json();
        })
        .catch(error => { cached.delete(path); throw error; }));
    }
    return cached.get(path);
  }

  async function manifest() {
    const data = await json('manifest.json', true);
    if (data.version !== 1 || !data.indexes || !Object.keys(data.indexes).length) {
      throw new Error('Invalid archive manifest');
    }
    return data;
  }

  async function collections() {
    const data = await manifest();
    const labels = data.collections || {diplodocus: 'Diplodocus', douglass: 'Earl Douglass'};
    const keys = [...Object.keys(labels), ...Object.keys(data.indexes).filter(key => !Object.hasOwn(labels, key))]
      .filter(key => Object.hasOwn(data.indexes, key));
    return Object.fromEntries(keys.map(key => [key, Object.hasOwn(labels, key) ? labels[key] : key]));
  }

  async function records() {
    const data = await manifest();
    if (!index) index = (await Promise.all(Object.values(data.indexes).map(path => json(path)))).flat();
    if (index.length !== data.records) throw new Error('Incomplete archive index');
    return index;
  }

  function plain(text) {
    return String(text ?? '').toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
  }

  function searchTerms(query) {
    return plain(query).match(/[\p{L}\p{N}]+/gu) || [];
  }

  function searchable(row) {
    return plain([row.collection, row.title, row.sender, row.recipient, row.genre, row.date, row.holding, row.series,
      row.item_id, row.node, row.id, row.summary, row.evidence].join(' '));
  }

  function documentGroup(genre) {
    const type = plain(genre);
    if (/correspondence|letters?|telegram/.test(type) && !/report/.test(type)) return 'letters';
    if (/reports?|notes|lists|schedules/.test(type)) return 'reports';
    if (/claims?|financial|bill of lading|receipts?|labor/.test(type)) return 'business';
    if (/maps?|drawings?|photographs?|sketch/.test(type)) return 'visual';
    if (/clippings?|publications?|press releases?/.test(type)) return 'print';
    return 'other';
  }

  function pageLabel(count, hasText) {
    return `${count} ${count === 1 ? 'page' : 'pages'}${hasText ? ' + transcript' : ''}`;
  }

  async function postings(terms) {
    if (!terms.length) return new Map();
    const data = await manifest();
    const hits = await Promise.all(terms.map(async term => {
      const key = Array.from(term).slice(0, 2).join('');
      const path = key.length >= 2 && Object.hasOwn(data.terms, key) && data.terms[key];
      if (!path) return [term, new Set()];
      const vocabulary = await json(path);
      const nodes = Object.entries(vocabulary).flatMap(([word, records]) => word.startsWith(term) ? records : []);
      return [term, new Set(nodes)];
    }));
    return new Map(hits);
  }

  async function read(row) {
    const data = await json(row.file);
    if (data.letter.letter_id !== row.id) throw new Error('Archive record identifier mismatch');
    return data;
  }

  function randomRecord(rows, currentId) {
    const pool = rows.filter(row => row.has_text && row.id !== currentId);
    return pool[Math.floor(Math.random() * pool.length)];
  }

  return {collections, records, searchTerms, searchable, documentGroup, pageLabel, postings, read, randomRecord};
})();

// Historical record bookmarks first reach the folder reader. Only route IDs
// present in the published archive. Other readers and folder shortcuts stay put.
if (typeof window !== 'undefined' && document.getElementById('reader-home')) {
  const destination = new URL('./', document.currentScript.src);
  const id = new URLSearchParams(location.search).get('letter');
  if (/^ltr_[a-f0-9]{32}$/.test(id) && destination.pathname !== location.pathname) {
    CMUArchive.records().then(rows => {
      if (rows.some(row => row.id === id)) {
        destination.search = location.search;
        destination.hash = location.hash;
        location.replace(destination);
      }
    }).catch(() => { /* The existing reader handles unavailable catalogues. */ });
  }
}

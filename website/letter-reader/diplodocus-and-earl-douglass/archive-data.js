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
    if (data.version !== 1 || !data.indexes.diplodocus || !data.indexes.douglass) {
      throw new Error('Invalid archive manifest');
    }
    return data;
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
    const pool = rows.filter(row => row.id !== currentId);
    return pool[Math.floor(Math.random() * pool.length)];
  }

  return {records, searchTerms, searchable, postings, read, randomRecord};
})();

'use strict';

const CMUArchive = (() => {
  const root = typeof document === 'undefined' ? null : new URL('./', document.currentScript.src);
  const cached = new Map();
  const limit = 96;
  const bucket = text => Array.from(text).reduce((n,c) => (n*31+c.codePointAt(0)) & 255, 0)
    .toString(16).padStart(2,'0');

  function json(path, stable = false) {
    if (!stable && !/^data\/([a-f0-9]{2})\/(?:browse|route|pack|terms|match|filters|directory|choices|first|calendar|people)-\1[a-f0-9]{62}\.json$/.test(path)) {
      throw new Error('Invalid archive asset');
    }
    if (!cached.has(path)) {
      if (cached.size >= limit) cached.delete(cached.keys().next().value);
      cached.set(path, fetch(new URL(path, root), {cache: stable ? 'no-cache' : 'force-cache'})
        .then(response => {
          if (!response.ok) throw new Error('Archive data unavailable');
          return response.json();
        })
        .catch(error => { cached.delete(path); throw error; }));
    }
    return cached.get(path);
  }

  // Keep one manifest and directory for this tab, even as the bounded data cache evicts pages.
  let release, directoryPromise;
  function manifest() {
    return release ??= json('manifest.json', true).then(data => {
      if (data.version !== 2 || !data.directory || !data.collections) throw new Error('Invalid archive manifest');
      return data;
    }).catch(error => { release = null; throw error; });
  }

  function directory() {
    return directoryPromise ??= manifest().then(m => json(m.directory))
      .catch(error => { directoryPromise = null; throw error; });
  }

  async function locate(id) {
    if (!/^ltr_[a-f0-9]{32}$/.test(id)) return null;
    const table = await directory();
    id = table.aliases?.[id] ?? id;
    const path = table.route[id.slice(4,6)];
    return path ? (await json(path))[id] ?? null : null;
  }

  async function rows(numbers, table = null) {
    table ??= await directory();
    const pages = new Map();
    for (const n of numbers) {
      const page = Math.floor(n/table.size);
      if (!pages.has(page)) pages.set(page, json(table.browse[page]));
    }
    return Promise.all(numbers.map(async n => {
      const row = (await pages.get(Math.floor(n/table.size)))[n % table.size];
      if (!row) throw new Error('Missing browse row');
      return row;
    }));
  }

  async function read(row) {
    const data = (await json(row.file))[row.id];
    if (data?.letter?.letter_id !== row.id) throw new Error('Archive record identifier mismatch');
    return data;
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

  async function postings(word, scope) {
    const table = await directory();
    const chars = Array.from(word);
    const grams = chars.length <= 3 ? [word] : [...new Set(chars.slice(2).map((_,i)=>chars.slice(i,i+3).join('')))];
    const bit = 1 << table.scopes.indexOf(scope);
    const lists = await Promise.all(grams.map(async gram => {
      const path = table.match[bucket(gram)];
      return path ? (await json(path))[gram] || [] : [];
    }));
    lists.sort((a,b)=>a.length-b.length);
    const candidates = new Set(lists[0].filter(v=>v & bit).map(v=>Math.floor(v/64)));
    for (const list of lists.slice(1)) {
      if (!candidates.size) break;
      const keep = new Set();
      for (const v of list) if (v & bit && candidates.has(Math.floor(v/64))) keep.add(Math.floor(v/64));
      for (const n of candidates) if (!keep.has(n)) candidates.delete(n);
    }
    // A whole metadata word proves a hit without fetching a row to confirm its trigrams.
    const hits = new Set();
    const exact = chars.length > 3 && table.match[bucket(word)];
    if (exact) for (const v of (await json(exact))[word] || []) {
      if (v & bit) hits.add(Math.floor(v/64));
    }
    if (chars.length >= 2 && ['all','text','places'].includes(scope)) {
      const path = table.terms[bucket(chars.slice(0,2).join(''))];
      if (path) for (const [key, numbers] of Object.entries(await json(path))) {
        if (key.startsWith(word)) for (const n of numbers) hits.add(n);
      }
    }
    return {word, hits, candidates, exact:chars.length <= 3};
  }

  // Only editorially matched article URLs, never a search derived from a name.
  function wikipedia(person) {
    const url = person.wikipedia;
    const match = /^https:\/\/([a-z]+)\.wikipedia\.org\/wiki\/[^\s?#]+$/.exec(url);
    if (!match) return null;
    const lang = match[1];
    const label = lang==='en' ? 'Wikipedia' : 'Wikipedia ('+lang.toUpperCase()+')';
    return {url, lang, label:label+' ↗'};
  }

  return {manifest, directory, json, locate, rows, searchTerms, searchable, documentGroup, postings, read, wikipedia};
})();

if (typeof module === 'object' && module.exports) module.exports = CMUArchive;

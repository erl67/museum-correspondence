'use strict';

const pageSize = 50;
const collectionNames = { diplodocus: 'Diplodocus archive', douglass: 'Douglass archive' };
const collectionKeys = Object.keys(collectionNames);
const selectKeys = ['sender', 'recipient', 'year', 'period', 'type', 'view'];
const months = 'january february march april may june july august september october november december'.split(' ');

function plainSearch(text) {
  return String(text ?? '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase();
}

function documentGroup(genre) {
  const type = plainSearch(genre);
  if (/correspondence|letters?|telegram/.test(type) && !/report/.test(type)) return 'letters';
  if (/reports?|notes|lists|schedules/.test(type)) return 'reports';
  if (/claims?|financial|bill of lading|receipts?|labor/.test(type)) return 'business';
  if (/maps?|drawings?|photographs?|sketch/.test(type)) return 'visual';
  if (/clippings?|publications?|press releases?/.test(type)) return 'print';
  return 'other';
}

function catalogueEntry(item) {
  const year = item.date.match(/\b\d{4}\b/)?.[0];
  const writtenDate = plainSearch(item.date).match(/^(?:(\d{1,2})\s+)?([a-z]+)\s+\d{4}$/);
  const monthIndex = months.indexOf(writtenDate?.[2]);
  const sortDate = `${year || '9999'}-${String(monthIndex < 0 ? 13 : monthIndex + 1).padStart(2, '0')}-${(writtenDate?.[1] || '32').padStart(2, '0')}`;
  return { item, collection: item.collection, year, month: months[monthIndex], sortDate, type: documentGroup(item.genre),
    sender: personKey(item.sender), recipient: personKey(item.recipient),
    search: CMUArchive.searchable(item) };
}

function personKey(name) { return plainSearch(name).replace(/[^\p{L}\p{N}]/gu, ''); }

function matches(entry, filters, terms, postingLists) {
  if (!filters.collection.includes(entry.collection)) return false;
  for (const role of ['sender', 'recipient']) {
    if (filters[role] !== 'all' && entry[role] !== filters[role]) return false;
  }
  if (filters.year !== 'all' && (entry.year || 'undated') !== filters.year) return false;
  if (filters.type !== 'all' && entry.type !== filters.type) return false;
  if (filters.view === 'scans' && !entry.item.scans) return false;
  if (filters.view === 'text' && !entry.item.has_text) return false;
  const year = Number(entry.year);
  if (filters.period === 'wyoming' && !(year === 1899 || year === 1900)) return false;
  if (filters.period === 'before' && !(year < 1899)) return false;
  if (filters.period === 'after' && !(year > 1900)) return false;
  if (filters.period === 'undated' && entry.year) return false;
  return terms.every(term => entry.search.includes(term) || postingLists.get(term)?.has(entry.item.node));
}

function make(tag, text, parent, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  if (parent) parent.append(node);
  return node;
}

function pageLink(filters, page) {
  const url = new URL('./', location.href);
  if (!filters.collection.length) url.searchParams.set('collection', 'none');
  else if (filters.collection.length < collectionKeys.length) {
    for (const collection of filters.collection) url.searchParams.append('collection', collection);
  }
  for (const key of [...selectKeys, 'q']) {
    const value = filters[key];
    if (value && value !== 'all') url.searchParams.set(key, value);
  }
  if (page > 1) url.searchParams.set('page', page);
  return url;
}

function render(found, filters, currentPage) {
  const results = document.getElementById('archive-results');
  const count = document.getElementById('result-count');
  const pager = document.getElementById('archive-pagination');
  results.replaceChildren();
  pager.replaceChildren();
  pager.hidden = true;
  if (!found.length) {
    count.textContent = 'No records match these filters.';
    return;
  }
  const totalPages = Math.ceil(found.length / pageSize);
  const page = Math.min(Math.max(currentPage, 1), totalPages);
  const start = (page - 1) * pageSize;
  count.textContent = `${start + 1}–${Math.min(start + pageSize, found.length)} of ${found.length.toLocaleString()} records`;
  const yearCounts = new Map();
  for (const {year} of found) yearCounts.set(year, (yearCounts.get(year) || 0) + 1);
  let previousYear, previousMonth, list;
  for (const entry of found.slice(start, start + pageSize)) {
    const year = entry.year || 'Undated';
    if (year !== previousYear) {
      make('h2', year, results, 'archive-year');
      previousYear = year;
      previousMonth = null;
      list = null;
    }
    const splitMonths = entry.year && yearCounts.get(entry.year) >= 24;
    if (splitMonths && (!list || entry.month !== previousMonth)) {
      const month = entry.month;
      make('h3', month ? month[0].toUpperCase() + month.slice(1) : 'Month unknown', results, 'archive-month');
      previousMonth = month;
      list = null;
    }
    if (!list) list = make('ul', '', results, 'archive-list');
    const row = make('li', '', list);
    const title = make('a', entry.item.display_title || entry.item.title, row, 'archive-title');
    title.href = new URL('/letter/' + encodeURIComponent(entry.item.id), location.origin);
    const description = [entry.item.date, collectionNames[entry.collection], entry.item.genre];
    const metadata = make('p', '', row, 'archive-meta');
    for (const value of description.filter(Boolean)) make('span', value, metadata);
    const access = make('div', '', row, 'archive-access');
    const scans = entry.item.scans;
    if (scans) make('span', `${scans} ${scans === 1 ? 'scan' : 'scans'}${entry.item.has_text ? ' and transcription' : ''}`, access);
    if (/^https:\/\/digitalcollections\.library\.cmu\.edu\/node\/\d+$/.test(entry.item.source_url)) {
      const cite = make('a', 'CMU source', access);
      cite.href = entry.item.source_url;
      cite.setAttribute('aria-label', 'CMU source for ' + entry.item.title);
    }
  }
  if (totalPages <= 1) return;
  pager.hidden = false;
  if (page > 1) make('a', '← Previous', pager, 'button').href = pageLink(filters, page - 1);
  make('span', `Page ${page} of ${totalPages}`, pager);
  if (page < totalPages) make('a', 'Next →', pager, 'button').href = pageLink(filters, page + 1);
}

async function start() {
  const form = document.getElementById('find-records');
  let entries;
  try {
    entries = (await CMUArchive.records()).map(catalogueEntry)
      .sort((a, b) => a.sortDate.localeCompare(b.sortDate));
  } catch {
    document.getElementById('result-count').textContent = 'The catalogue could not be loaded. Reload to try again.';
    return;
  }
  const params = new URLSearchParams(location.search);
  const requestedCollections = params.getAll('collection');
  if (requestedCollections.some(value => collectionKeys.includes(value)) || requestedCollections.includes('none')) {
    for (const field of form.querySelectorAll('[name="collection"]')) field.checked = requestedCollections.includes(field.value);
  }
  for (const role of ['sender', 'recipient']) {
    const choices = new Map(entries.filter(entry => entry[role]).map(entry => [entry[role], entry.item[role]]));
    for (const [key, label] of [...choices].sort((a, b) => a[1].localeCompare(b[1]))) {
      make('option', label, form.elements.namedItem(role)).value = key;
    }
  }
  for (const year of [...new Set(entries.map(entry => entry.year).filter(Boolean))].sort()) {
    make('option', year, form.elements.namedItem('year')).value = year;
  }
  for (const key of selectKeys) {
    const control = form.elements.namedItem(key);
    const values = Array.from(control.options, option => option.value);
    if (values.includes(params.get(key))) control.value = params.get(key);
  }
  form.elements.namedItem('q').value = (params.get('q') || '').slice(0, 200);
  form.hidden = false;
  const filters = () => {
    const data = new FormData(form);
    return {...Object.fromEntries(data), collection: data.getAll('collection'), q: String(data.get('q')).trim()};
  };
  let searchVersion = 0;
  const show = async (selected, page) => {
    const version = ++searchVersion;
    const terms = CMUArchive.searchTerms(selected.q);
    let postings;
    const status = document.getElementById('result-count');
    if (terms.length) status.textContent = 'Searching archive records…';
    try {
      postings = await CMUArchive.postings(terms);
    } catch {
      if (version === searchVersion) status.textContent = 'The search could not be loaded. Try again.';
      return;
    }
    if (version === searchVersion) {
      render(entries.filter(entry => matches(entry, selected, terms, postings)), selected, page);
    }
  };
  const go = event => {
    event.preventDefault();
    const selected = filters();
    history.replaceState(null, '', pageLink(selected, 1));
    show(selected, 1);
  };
  form.addEventListener('submit', go);
  form.addEventListener('change', event => { if (event.target.name !== 'q') go(event); });
  document.getElementById('clear-filters').addEventListener('click', event => {
    form.reset();
    go(event);
    form.elements.namedItem('q').focus();
  });
  const random = document.getElementById('archive-random');
  random.disabled = false;
  random.addEventListener('click', () => {
    const collections = filters().collection;
    const pool = entries.filter(entry => !collections.length || collections.includes(entry.collection));
    const row = CMUArchive.randomRecord(pool.map(entry => entry.item));
    if (row) location.assign(new URL('/letter/' + row.id, location.origin));
  });
  show(filters(), Number.parseInt(params.get('page'), 10) || 1);
}

start();

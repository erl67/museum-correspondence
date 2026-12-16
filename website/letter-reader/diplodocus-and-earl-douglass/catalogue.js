'use strict';

const pageSize = 50;
const collectionNames = { diplodocus: 'Diplodocus archive', douglass: 'Douglass archive' };
const collectionKeys = Object.keys(collectionNames);
const selectKeys = ['sender', 'recipient', 'year', 'period', 'type', 'view'];
const months = 'january february march april may june july august september october november december'.split(' ');
const nameOrder = new Intl.Collator('en', {sensitivity: 'base', ignorePunctuation: true});

function plainSearch(text) {
  return String(text ?? '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase();
}

function catalogueEntry(item) {
  const year = item.date.match(/\b\d{4}\b/)?.[0];
  const writtenDate = plainSearch(item.date).match(/^(?:(\d{1,2})\s+)?([a-z]+)\s+\d{4}$/);
  const monthIndex = months.indexOf(writtenDate?.[2]);
  const sortDate = `${year || '9999'}-${String(monthIndex < 0 ? 13 : monthIndex + 1).padStart(2, '0')}-${(writtenDate?.[1] || '32').padStart(2, '0')}`;
  return { item, collection: item.collection, year, month: months[monthIndex], sortDate, type: CMUArchive.documentGroup(item.genre),
    sender: personKey(item.sender), recipient: personKey(item.recipient),
    search: CMUArchive.searchable(item) };
}

function personKey(name) {
  const key = plainSearch(name).replace(/[^\p{L}\p{N}]/gu, '');
  return key === 'edouglass' ? 'earldouglass' : key;
}

function personLabel(name) {
  const label = name.trim().replace(/^\(([^()]+)\)$/, '$1');
  const heading = label.split(/\s*[,()]/, 1)[0];
  // The archive uses the same sender and recipient fields for people and institutions.
  const organization = /&|\bc\/o\b|\b(?:ambassador|bank|co|commission|company|department|director|excellency|herald|institute|institution|insurance|line|lloyds|museum|office|of|railroad|railway|receiver|rr|times|trust|university)\b/i;
  if (organization.test(heading)) return name;
  const subject = heading.split(/\s+and\s+/i, 1)[0];
  const parts = subject.split(/\s+/);
  if (parts.length < 2) return name;
  let surname = parts.length - 1;
  while (surname > 1 && /^(?:d['’]|de|del|la|van|von)$/i.test(parts[surname - 1])) surname--;
  const givenNames = parts.slice(0, surname).join(' ');
  return `${parts.slice(surname).join(' ')}, ${givenNames}${label.slice(subject.length)}`;
}

function matches(entry, filters, terms, postingLists) {
  if (!filters.collection.includes(entry.collection)) return false;
  for (const role of ['sender', 'recipient']) {
    if (filters[role] !== 'all' && entry[role] !== filters[role]) return false;
  }
  if (filters.year !== 'all' && (entry.year || 'undated') !== filters.year) return false;
  if (filters.type !== 'all' && entry.type !== filters.type) return false;
  if (filters.view === 'scans' && (!entry.item.scans || entry.item.has_text)) return false;
  if (filters.view === 'text' && (!entry.item.scans || !entry.item.has_text)) return false;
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
    const link = make('a', '', row, 'archive-row');
    link.href = new URL('/letter/' + encodeURIComponent(entry.item.id), location.origin);
    make('span', entry.item.display_title || entry.item.title, link, 'archive-title');
    const description = [entry.item.date, collectionNames[entry.collection], entry.item.genre];
    const metadata = make('span', '', link, 'archive-meta');
    description.filter(Boolean).forEach((value, i) => {
      const part = make('span', '', metadata);
      if (i) make('span', ' · ', part, 'archive-meta-separator');
      part.append(value);
    });
    const scans = entry.item.scans;
    if (scans) make('span', CMUArchive.pageLabel(scans, entry.item.has_text), link, 'archive-access');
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
  const collectionButtons = [...form.querySelectorAll('button[data-collection]')];
  const selectCollections = keys => {
    for (const button of collectionButtons) {
      button.setAttribute('aria-pressed', String(keys.includes(button.dataset.collection)));
    }
  };
  if (requestedCollections.some(value => collectionKeys.includes(value)) || requestedCollections.includes('none')) {
    selectCollections(requestedCollections);
  }
  for (const role of ['sender', 'recipient']) {
    const choices = new Map(entries.filter(entry => entry[role]).map(entry => [entry[role], entry.item[role]]));
    if (choices.has('earldouglass')) choices.set('earldouglass', 'Earl Douglass');
    const labels = Array.from(choices, ([key, name]) => [key, personLabel(name)]);
    for (const [key, label] of labels.sort((a, b) => nameOrder.compare(a[1], b[1]))) {
      make('option', label, form.elements.namedItem(role)).value = key;
    }
  }
  for (const year of [...new Set(entries.map(entry => entry.year).filter(Boolean))].sort()) {
    make('option', year, form.elements.namedItem('year')).value = year;
  }
  for (const key of selectKeys) {
    const control = form.elements.namedItem(key);
    const values = Array.from(control.options, option => option.value);
    const requested = params.get(key);
    const value = key === 'sender' || key === 'recipient' ? personKey(requested) : requested;
    if (values.includes(value)) control.value = value;
  }
  form.elements.namedItem('q').value = (params.get('q') || '').slice(0, 200);
  form.hidden = false;
  const filters = () => {
    const data = Object.fromEntries(new FormData(form));
    const collection = collectionButtons.filter(button => button.getAttribute('aria-pressed') === 'true')
      .map(button => button.dataset.collection);
    return {...data, collection, q: data.q.trim()};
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
  for (const button of collectionButtons) {
    button.addEventListener('click', event => {
      button.setAttribute('aria-pressed', String(button.getAttribute('aria-pressed') !== 'true'));
      go(event);
    });
  }
  document.getElementById('clear-filters').addEventListener('click', event => {
    form.reset();
    selectCollections(collectionKeys);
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

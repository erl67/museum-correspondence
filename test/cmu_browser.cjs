'use strict';
// Run via test/run_cmu_browser.py. All pages and assets come from disk, including discovery.js.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const [preview, site, dist] = process.argv.slice(2);
const archive = path.join(site, 'correspondence');
const read = name => JSON.parse(fs.readFileSync(path.join(archive, name)));
const manifest = read('manifest.json');
const directory = read(manifest.directory);
const rows = directory.browse.flatMap(read);
const folders = read('letters/catalogue.json').folders;
const person = read(manifest.people).find(p => p.bio && !p.identificationOnly);
const preferred = 'https://cmbirds.org/correspondence/';
const compact = text => text.replace(/[\s-]+/g,'');
const {entryFor, recordMetadata} = require(path.join(preview,'correspondence/catalogue.js'));
const records = new Map();
const titles = new Set(), descriptions = new Set();
let last, pack;
for (const row of [...rows].sort((a,b)=>a.file.localeCompare(b.file))) {
  if (last!==row.file) {
    last = row.file;
    pack = read(last);
  }
  const meta = recordMetadata(entryFor(row,manifest.collections),pack[row.id].letter);
  assert.ok(meta.title && !titles.has(meta.title),'Expected a unique title for '+row.id);
  assert.ok(meta.description && !descriptions.has(meta.description),'Expected a unique description for '+row.id);
  titles.add(meta.title);
  descriptions.add(meta.description);
  records.set(row.id,meta);
}
console.log('Checked distinct public titles and descriptions for',records.size,'archive records.');
const sourceTitles = Object.fromEntries(['index.html','people.html','letters/index.html'].map(name => {
  const html = fs.readFileSync(path.join(preview,'correspondence',name),'utf8');
  return [name, html.match(/<title>([^<]+)<\/title>/)[1]];
}));

async function exercise(browser, base, mobile) {
  const context = await browser.newContext({offline:true, serviceWorkers:'block',
    viewport: mobile ? {width:390,height:844} : {width:1280,height:900}});
  const root = base+'correspondence/';
  const problems = [];
  let future = false;
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    const resource = url.origin+url.pathname;
    if (resource.startsWith(base)) {
      let file = decodeURIComponent(resource.slice(base.length));
      if (file.endsWith('/')) file += 'index.html';
      if (file.startsWith('scans/Correspondence/')) {
        return route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1200"/>'});
      }
      if (/^[a-zA-Z0-9_/-]+\.[a-z]+$/.test(file)) {
        let local = path.join(preview,file);
        if (file.startsWith('correspondence/') && file.endsWith('.json')) {
          local = future ? path.join(preview,'future',file.slice('correspondence/'.length)) : path.join(site,file);
        } else if (file.startsWith('assets/') && file!=='assets/discovery.js') local = path.join(dist,file);
        if (fs.existsSync(local)) return route.fulfill({path:local});
      }
    }
    problems.push('Unexpected request '+resource);
    await route.abort();
  });
  const page = await context.newPage();
  page.setDefaultTimeout(6000);
  page.on('pageerror', error => problems.push(error.message));

  async function check(suffix, marker, title, source='index.html') {
    await page.locator(marker).first().waitFor();
    await page.waitForFunction(expected => document.querySelector('link[rel=canonical]')?.href===expected,preferred+suffix);
    const head = await page.evaluate(()=>({
      canonical:[...document.querySelectorAll('link[rel~=canonical]')].map(t=>t.href),
      og:[...document.querySelectorAll('meta[property="og:title"]')].map(t=>t.content),
      robots:[...document.querySelectorAll('meta[name=robots]')].map(t=>t.content),
      description:document.querySelector('meta[name=description]').content,title:document.title
    }));
    assert.deepEqual(head.canonical,[preferred+suffix]);
    assert.deepEqual(head.og,[sourceTitles[source]]);
    assert.doesNotMatch(head.robots.join(','),/noindex|nofollow|noarchive/i);
    assert.match(head.title,title);
    assert.ok(head.description.trim());
    return head;
  }

  let home;
  async function letter(id) {
    const row = rows.find(r=>r.id===id);
    const entry = read(row.file)[id].letter;
    const head = await check('?letter='+id,'#gallery .headname',/correspondence/);
    assert.equal(head.title,records.get(id).title);
    assert.equal(head.description,records.get(id).description);
    assert.ok(head.title.includes(manifest.collections[row.collection]));
    assert.notEqual(head.description, home.description);
    if (row.has_text) {
      const i = entry.pages.findIndex(p=>p.text?.trim());
      assert.ok(i>=0);
      const text = page.locator('#gallery .paperText').nth(i);
      assert.ok(await text.isVisible(), 'Transcription visible on arrival');
      assert.ok(compact(await text.innerText()).includes(compact(entry.pages[i].text).slice(0,90)));
    }
    return head;
  }

  try {
    await page.goto(root);
    home = await check('','#list h3',/Museum Correspondence Archive/);
    await page.goto(root+'index.html?collection=carnegie&collection=douglass');
    assert.deepEqual(await check('','#list h3',/Museum Correspondence Archive/),home);
    for (const [key,label] of Object.entries(manifest.collections)) {
      const record = rows.find(r=>r.collection===key && r.has_text);
      await page.goto(root+'?collection='+key);
      const collection = await check('?collection='+key,'#list h3',/correspondence/i);
      assert.ok(collection.title.includes(label) && collection.description.includes(label));
      await page.goto(root+'?letter='+record.id);
      await letter(record.id);
    }
    await page.goto(root+'?collection=douglass');
    await check('?collection=douglass','#list h3',/Earl Douglass/);
    await page.locator('#tabs button[data-group=carnegie]').click();
    await check('?collection=carnegie','#list h3',/Andrew Carnegie/);
    const first = page.locator('#list h3 a[data-reader]').first();
    const id = await first.getAttribute('data-reader');
    await first.click();
    const firstHead = await letter(id);
    const next = page.locator('#gallery .readerTop [data-direction=next]');
    const second = await next.getAttribute('data-reader');
    await next.click();
    const secondHead = await letter(second);
    assert.notEqual(firstHead.title,secondHead.title);
    await page.goBack();
    assert.deepEqual(await letter(id),firstHead);
    await page.goForward();
    assert.deepEqual(await letter(second),secondHead);
    await page.locator('#gallery .readerTop [data-v=return]').click();
    await check('?collection=carnegie','#list h3',/Andrew Carnegie/);
    await page.locator('#tabs button[data-group=""]').click();
    assert.deepEqual(await check('','#list h3',/Museum Correspondence Archive/),home);
    const [alias,original] = Object.entries(directory.aliases)[0];
    await page.goto(root+'?letter='+alias);
    await letter(original);
    await page.goto(root+'letters/?Smith');
    const smith = await check('letters/?folder=Smith,%20Daisy-and-Herbert','#results details[open]',/Smith letters/,'letters/index.html');
    assert.match(smith.description,/Smith, Daisy-and-Herbert/);
    await page.goto(root+'letters/?Shufeldt');
    await check('letters/','#results details[open]',/Smith and Shufeldt/,'letters/index.html');
    assert.equal(await page.locator('#results details[open]').count(),2);

    for (const folder of folders) {
      const suffix = 'letters/?folder='+encodeURIComponent(folder.name).replaceAll('%2C',',');
      await page.goto(root+suffix);
      const group = await check(suffix,'#results details[open]',/letters \| CMNH bird correspondence/,'letters/index.html');
      assert.ok(group.description.includes(folder.name));
      const item = folder.letters.find(l=>l.pages[0]?.text);
      const link = 'letters/?letter='+item.letter_id;
      await page.goto(root+link);
      const head = await check(link,'.transcript-sheet pre',/→/,'letters/index.html');
      assert.ok(head.title.startsWith(await page.locator('.letter-heading h2').innerText()));
      assert.equal(head.description,item.summary.slice(0,200));
      assert.equal((await page.locator('.transcript-sheet pre').first().innerText()).trim(),item.pages[0].text.trim());
      await page.goBack();
      await check(suffix,'#results details[open]',/letters \| CMNH/,'letters/index.html');
      await page.goForward();
      await check(link,'.transcript-sheet pre',/→/,'letters/index.html');
    }
    await page.goto(root+'people.html');
    await check('people.html','#entries details',/Correspondence biographies/,'people.html');
    assert.ok((await page.locator('#entries').textContent()).includes(person.bio.slice(0,50)));
    assert.equal(await page.locator('#entries details[open]').count(),0);
    await page.goto(root+'people.html?q='+encodeURIComponent(person.name)+'&exact=1');
    const bio = await check('people.html','#entries details[open] .note',/Correspondence biography/,'people.html');
    assert.ok(bio.title.includes(person.name) && bio.description.startsWith(person.bio.slice(0,30)));

    future = true;
    await page.goto(root+'?collection=future');
    await check('?collection=future','#list h3',/Future collection/);
    await page.locator('#tabs button[data-group=douglass]').click();
    await check('?collection=douglass','#list h3',/Earl Douglass/);
    await page.goBack();
    await check('?collection=future','#list h3',/Future collection/);
    await page.goForward();
    await check('?collection=douglass','#list h3',/Earl Douglass/);
    assert.deepEqual(problems,[]);
    console.log('Passed',base, mobile?'mobile':'desktop','with all requests intercepted.');
  } catch (error) {
    console.error(page.url(),problems,await page.title(),await page.locator('link[rel=canonical]').evaluateAll(nodes=>nodes.map(n=>n.href)));
    throw error;
  } finally { await context.close(); }
}

(async()=>{
  const browser = await chromium.launch({headless:true,channel:process.env.CMU_BROWSER_CHANNEL || 'msedge',
    args:['--disable-background-networking']});
  try {
    await exercise(browser,'https://cmbirds.org/',false);
    await exercise(browser,'https://secondary.test/birds/',true);
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});

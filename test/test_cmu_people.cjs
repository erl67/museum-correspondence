'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {prepare,selectPeople,countURL} = require('../website/correspondence/people.js');
const {wikipedia} = require('../website/correspondence/archive-data.js');

test('article links require a matched Wikipedia page and indicate the language',()=>{
  assert.equal(wikipedia({name:'Smith'}),null);
  for (const url of ['javascript:alert(1)','https://en.wikipedia.org.example.com/wiki/X','https://en.wikipedia.org/wiki/']) {
    assert.equal(wikipedia({wikipedia:url}),null);
  }
  const url = 'https://en.wikipedia.org/wiki/Earl_Douglass';
  assert.deepEqual(wikipedia({wikipedia:url}),{url,lang:'en',label:'Wikipedia ↗'});
  assert.equal(wikipedia({wikipedia:'https://de.wikipedia.org/wiki/Jacob_Wortman'}).label,'Wikipedia (DE) ↗');
});

const stats = (sent,received)=>({sent,received,uncertain:0,label:''});
const index = [
  {name:'Douglass, Earl',aliases:['E. Douglass','Earl Douglass','Douglass'],groups:{a:stats(5,1),b:stats(2,4)}},
  {name:'Douglass, Pearl',groups:{b:stats(1,8)}},
  {name:'Téllez, I.',groups:{a:stats(2,0)}}
].map(prepare);

test('count links use the archive directory, exact person, selected role and collection',()=>{
  const base = 'https://example.test/birds/correspondence/people.html?q=Scott&sort=sent';
  for (const role of ['sent','received','total']) {
    const url = new URL(countURL('Scott, James B.',role,'carnegie'),base);
    assert.equal(url.pathname,'/birds/correspondence/');
    assert.deepEqual(Object.fromEntries(url.searchParams),{
      correspondent:'Scott, James B.',role,type:'letter',order:'Oldest first',collection:'carnegie'
    });
  }
  assert.equal(new URL(countURL('Téllez, I.','total',''),base).searchParams.has('collection'),false);
});

test('search handles either order, initials, diacritics and ambiguous surnames',()=>{
  for (const text of ['earl douglass','E. Douglass','DOUGLASS, Earl','earl doug']) {
    assert.equal(selectPeople(index,'','name',text)[0].person.name,'Douglass, Earl');
  }
  assert.equal(selectPeople(index,'','name','Tellez').length,1);
  assert.equal(selectPeople(index,'','name','Douglass').length,2);
  assert.equal(selectPeople(index,'','name','Douglass','Douglass, Pearl').length,1);
  assert.equal(selectPeople(index,'a','name','Pearl').length,0);
});

test('sort and totals reflect the chosen collection without changing other views',()=>{
  const top = (order,group='')=>selectPeople(index,group,order,'')[0];
  assert.equal(top('name').person.name,'Douglass, Earl');
  assert.equal(top('received').person.name,'Douglass, Pearl');
  assert.equal(top('sent').sent,7);
  assert.equal(top('total','a').total,6);
  assert.equal(top('total','b').total,9);
  assert.equal(top('total').total,12);
});

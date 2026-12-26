'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const script=fs.readFileSync(path.join(__dirname,'..','board.js'),'utf8');
// Tiny DOM fixture for testing view state without browser credentials or network.
class Element {
  constructor(text='',value=''){
    this.textContent=text;this.value=value;this.children=[];
    this.classList={toggle(){},add(){}};
  }
  add(n){if(!this.children.length)this.value=n.value;this.append(n)}
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=[];this.value='';nodes.forEach(n=>this.add(n))}
  setAttribute(k,v){this[k]=v}
  addEventListener(){}
  get words(){return [this.textContent,...this.children.map(n=>n?.words??String(n))].join(' ')}
}

function board(view){
  const nodes={},element=id=>nodes[id]??=new Element();
  const location=new URL('https://example.org/?view='+view);
  const env=vm.createContext({URL,URLSearchParams,location,Option:Element,
    history:{replaceState(a,b,url){location.href=url.href}},
    document:{getElementById:element,createElement:()=>new Element(),addEventListener(){}},
    fetch:()=>new Promise(()=>{}),setInterval(){},clearTimeout(){},setTimeout(){}});
  vm.runInContext(script,env);
  const job=(key,extra={})=>({key,company:'Example',location:'Anytown',title:key,url:'https://example.org/job',
    group:'matches',housing_signal:true,score:75,...extra});
  const jobs=[job('Form',{soon:true}),job('Mail'),job('Applied',{soon:true}),job('Hotel',{lodging_mode:'paid_hotel',group:'check'}),job('Room',{monthly_rent:0})];
  env.example={jobs,coverage:[],regions:{},sources:[],errors:[],updated:'2026-12-26T15:00:00Z'};
  env.sampleOwner={saved:[
    {key:'Form',job:jobs[0],status:'Draft',has_packet:true},
    {key:'Mail',job:{...jobs[1],draft_subject:'Sample'},status:'Draft'},
    {key:'Applied',job:jobs[2],status:'Applied',submitted:'2026-12-25T15:00:00Z',follow_up:'2026-12-30'}]};
  const run=s=>vm.runInContext(s,env);
  run('report=example;render()');
  return {element,location,run,signIn:()=>run('owner=sampleOwner;render()')};
}
test('travel bookmark stays selected even before the first report',async()=>{
  const b=board('travel');
  assert.equal(b.location.search,'?view=travel');
  assert.match(b.element('listing').words,/Paid hotel/);
  await b.element('shortcuts').children[1].onclick();
  assert.equal(b.location.search,'?view=free');
  assert.match(b.element('listing').words,/Room/);
  assert.doesNotMatch(b.element('listing').words,/Paid hotel/);
});
test('form, mail and receipt views stay separate and private',async()=>{
  const b=board('forms');
  const tracker=b.element('trackerInfo'),list=b.element('listing');
  assert.match(tracker.words,/Sign in/);
  assert.doesNotMatch(list.words,/Review draft|Gmail|Receipt recorded/);
  b.signIn();
  assert.match(tracker.words,/Form drafts · 1.*Gmail drafts · 1.*Confirmed · 1/);
  assert.equal(list.children.length,1);
  assert.match(list.words,/Review draft/);
  await tracker.children[2].onclick();
  assert.equal(b.location.search,'?view=mail');
  assert.match(list.words,/Find draft in Gmail/);
  assert.doesNotMatch(list.words,/Prepare application/);
  await tracker.children[3].onclick();
  assert.equal(b.location.search,'?view=receipts');
  assert.match(list.words,/Copy follow-up/);
  assert.doesNotMatch(list.words,/Prepare application/);
  b.run('owner=null;render()');
  assert.doesNotMatch(list.words,/Receipt recorded/);
});
test('private receipts suppress duplicate suggestions',()=>{
  const b=board('soon');
  assert.equal(b.element('listing').children.length,2);
  b.signIn();
  assert.equal(b.element('listing').children.length,1);
  assert.doesNotMatch(b.element('listing').words,/Applied/);
});
test('fast local pay view excludes unknown and orders by advertised pay speed',()=>{
  const b=board('cash');
  b.run(`report.jobs=[{key:'weekly',title:'Weekly',company:'Example',location:'Carmel, IN',group:'local',score:90,local_cash:true,pay_timing:'weekly'},
    {key:'daily',title:'Daily',company:'Example',location:'Fishers, IN',group:'local',score:60,local_cash:true,pay_timing:'daily'},
    {key:'unknown',title:'Unknown',company:'Example',location:'Carmel, IN',group:'local',score:100,local_cash:false}];render()`);
  const list=b.element('listing');
  assert.equal(list.children.length,2);
  assert.match(list.children[0].words,/Same\/next-day pay advertised/);
  assert.match(list.children[1].words,/Weekly pay advertised/);
  assert.match(b.element('summary').textContent,/confirm first deposit/);
});

'use strict';
const $=id=>document.getElementById(id);
const el=(type,text='',className='')=>{
  const n=document.createElement(type);n.className=className;n.textContent=text;return n;
};
const box=(cls,...children)=>{const n=el('div','',cls);n.append(...children.filter(Boolean));return n};
const btn=(text,fn,cls='')=>{
  const b=el('button',text,cls);b.type='button';b.onclick=async()=>{
    b.disabled=true;try{await fn()}catch(e){say(e.message)}finally{b.disabled=false}
  };return b;
};
function link(title,url,cls=''){
  try{
    const u=new URL(url);if(u.protocol!=='https:'||u.username||u.password)return null;
    const a=el('a',title,cls);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a;
  }catch{return null}
}
function input(label,value='',type='text'){
  const l=el('label',label),i=el(type==='textarea'?'textarea':'input');
  if(type!=='textarea')i.type=type;
  if(type==='number'){i.min='0';i.step='any';i.inputMode='decimal'}
  i.value=value??'';l.append(i);return [l,i]
}
function detail(name,...children){
  const d=el('details');d.append(el('summary',name),box('details',...children));return d
}
function modal(title,...nodes){
  $('dialogTitle').textContent=title;
  $('content').replaceChildren(...nodes.filter(Boolean));
  if(!$('modal').open)$('modal').showModal();
  $('modal').scrollTop=0;
}
function closeModal(){$('modal').close();$('content').replaceChildren()}
$('close').onclick=closeModal;
$('modal').addEventListener('cancel',()=>{$('content').replaceChildren()});
let timer;
function say(text){
  if($('modal').open){
    let m=$('feedback');if(!m){m=el('div','','warn');m.id='feedback';$('content').prepend(m)}
    m.textContent=text;$('modal').scrollTop=0;return
  }
  $('notice').hidden=false;$('notice').textContent=text;
  clearTimeout(timer);timer=setTimeout(()=>$('notice').hidden=true,3300)
}
function local(k,otherwise){try{return JSON.parse(localStorage.getItem(k))??otherwise}catch{return otherwise}}
function put(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true}catch{say('This browser blocked storage. Sign in to save.');return false}}
const dollars=n=>Number.isFinite(n)?n.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}):'Unknown';
const dateText=s=>s?new Date(s).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZone:'America/Indiana/Indianapolis'})+' ET':'Pending';
// Track discovery separately from an employer recheck. Never refresh the age on a repeat.
function markRecentlyAdded(jobs){
  const key='nl.discovery.v1', prev=local(key,null), now=Date.now(), day=86400000;
  const known=new Map(Array.isArray(prev)?prev.filter(x=>Array.isArray(x)&&x.length===2&&Number.isFinite(x[1])&&now-x[1]<60*day):[]);
  const baseline=!Array.isArray(prev);
  for(const j of jobs){
    if(j.remote||!j.url||j.state!=='listed'||j.recheck_required||j.group==='later')continue;
    const id=j.id||j.key;
    const first=known.get(id)??(Number.isInteger(j.addition)?Date.parse((j.added_on||j.checked)+'T00:00:00-05:00'):baseline?now-8*day:now);
    known.set(id,first);
    j.newOnBoard=now-first<7*day;
    j.discovered=first;
  }
  if(jobs.length)try{localStorage.setItem(key,JSON.stringify([...known].slice(-3000)))}catch{}
}
const nextIds=new Set(["gxo-1455361100","cintas-242104","fedex-p25-93522","breck-514579","fedex-p25-94135","keystone-517248","vail-518808"]);
const clearKey='nl.handled.v1';
let handled=new Set(local(clearKey,[])||[]);
const handledKey=j=>j.id||j.key;
function manageList(rows,restore=false){
  const chosen=new Set();
  const save=btn(restore?'Restore selected':'Hide selected',()=>{
    const changed=new Set(handled);
    for(const key of chosen){if(restore)changed.delete(key);else changed.add(key)}
    if(!put(clearKey,[...changed]))return;
    handled=changed;closeModal();render();say(restore?'Restored on this phone.':'Hidden here. Use Show hidden to restore.')
  },'primary');
  const options=rows.map(j=>{
    const k=handledKey(j);
    const b=btn(j.title+' · '+j.company+' · '+j.location,()=>{
      if(chosen.has(k))chosen.delete(k);else chosen.add(k);
      b.setAttribute('aria-pressed',String(chosen.has(k)));
      b.textContent=(chosen.has(k)?'✓ ':'')+j.title+' · '+j.company+' · '+j.location;
      save.disabled=!chosen.size;
      save.textContent=(restore?'Restore selected':'Hide selected')+' ('+chosen.size+')'
    },'lite');
    b.setAttribute('aria-pressed','false');return b
  });
  save.disabled=true;
  modal(restore?'Restore jobs':'Clear handled jobs',el('p','Select jobs to '+(restore?'restore':'hide')+' on this phone. Your saved applications and receipts stay unchanged.','dim'),...options,save)
}
const shortcuts={next:'Next up',fresh:'New to board',soon:'Start soon',free:'No rent',travel:'Travel crews',cash:'Fast local pay'};
const groupNames={matches:'Best matches',...shortcuts,check:'Verify first',later:'Later starts',employer:'Employer feeds',remote:'Remote leads',local:'Local backup'};
const lodgingLabels={paid_hotel:'Paid hotel',reimbursed:'Reimbursed',allowance:'Allowance',unknown:'Confirm costs'};
function inGroup(j,g){
  if(g==='next')return j.newOnBoard&&(nextIds.has(j.id)||j.discovered>Date.parse('2026-12-29T03:48:00Z'));
  if(g==='fresh')return j.newOnBoard===true;
  if((g==='soon'||g==='free'||g==='cash')&&j.recheck_required)return false;
  if(g==='soon')return j.soon&&j.housing_signal&&!j.remote&&j.group!=='later';
  if(g==='free')return j.housing_signal&&j.monthly_rent===0&&!j.lodging_mode;
  if(g==='travel')return !!j.lodging_mode&&!j.remote;
  if(g==='cash')return j.local_cash===true;
  return j.group===g
}
const initialView=new URLSearchParams(location.search).get('view');
let report={jobs:[],regions:{},coverage:[],sources:[],errors:[]},owner=null,tab='search',hidden=false;
let previous=local('newlife.jobs',[]);if(!Array.isArray(previous))previous=[];
let phone=local('newlife.decisions',{}),byId=new Map(),live=new Map(),remembered=new Map();
const category=$('category'),region=$('region');
const savedViews={saved:'All',forms:'Form drafts',mail:'Gmail drafts',receipts:'Confirmed'};
let savedView=Object.hasOwn(savedViews,initialView)?initialView:'saved';
if(Object.hasOwn(savedViews,initialView))tab='saved';
function trackedView(r){
  if(r.submitted)return 'receipts';
  if(['Interview','Rejected','Offer'].includes(r.status))return 'saved';
  if(r.job?.draft_subject)return 'mail';
  return r.has_packet?'forms':'saved'
}
if(Object.hasOwn(groupNames,initialView))category.add(new Option(groupNames[initialView],initialView));
function rememberView(){
  const url=new URL(location.href);
  const v=tab==='saved'?savedView:category.value;
  if(!v||v==='matches')url.searchParams.delete('view');else url.searchParams.set('view',v);
  if(url.href!==location.href)history.replaceState(null,'',url)
}
let retry;
async function api(name,body,method=body?'POST':'GET'){
  const r=await fetch('/api/owner/'+name,{method,headers:{'Content-Type':'application/json','X-New-Life':'board'},
    body:body?JSON.stringify(body):undefined,cache:'no-store'});
  let d={};try{d=await r.json()}catch{}
  if(!r.ok){
    if(r.status===401&&name!=='login'){owner=null;render()}
    throw Error(typeof d.detail==='string'?d.detail:'Connection interrupted. Try again.')
  }
  return d
}
async function workspace(){
  owner=await api('workspace');render()
}
async function load(){
  clearTimeout(retry);
  try{
    const r=await fetch('/api/opportunities',{cache:'no-store'});
    if(!r.ok)throw Error();
    report=await r.json();
    markRecentlyAdded(report.jobs);
    const old=region.value;
    region.replaceChildren(new Option('All regions',''));
    for(const [k,v] of Object.entries(report.regions))region.add(new Option(k+' · '+v,k));
    region.value=old;
    if(!report.updated)retry=setTimeout(load,15000);
    render()
  }catch{
    $('alert').textContent='Could not refresh. Check your connection and tap Refresh.';
    retry=setTimeout(load,30000)
  }
}
function setTab(t){
  savedView='saved';tab=t;hidden=false;region.value='';render()
}
function index(){
  live=new Map(report.jobs.map(j=>[j.key,j]));byId=new Map(live);remembered=new Map();
  for(const r of previous){
    if(!r||!r.title||!r.company)continue;
    const key=r.key||[r.title,r.company,r.location||''].join('|').toLowerCase();
    remembered.set(key,{job:{...r,key},key,status:r.status||'Saved',date:r.date,device:true})
  }
  for(const r of Object.values(phone))if(r?.job)remembered.set(r.key,r);
  for(const r of owner?.saved||[])remembered.set(r.key,r);
  for(const [key,r] of remembered)if(!byId.has(key))byId.set(key,{...r.job,key,archived:true})
}
function render(){
  index();const saved=tab==='saved';
  $('account').textContent=owner?'My profile':'Sign in';
  $('title').textContent=saved?'Your job tracker':({matches:'Jobs with housing',check:'Verify these leads',later:'Later starts',employer:'Employer feeds',remote:'Remote leads',local:'Local backup'}[category.value]||'Jobs with housing');
  const status=report.updated?report.coverage.length+'/7 regions · '+dateText(report.updated)+'  ›':'Checking regional feed…';
  $('coverage').textContent=status;
  $('alert').textContent=(report.engine==='paused'?'Sync paused. ':'')+(report.errors.length?report.errors.join(' · '):'');
  $('searchTab').classList.toggle('active',!saved);$('savedTab').classList.toggle('active',saved);
  $('savedTab').textContent='Saved'+([...remembered.values()].filter(r=>!['No','New'].includes(r.status)).length?' ('+[...remembered.values()].filter(r=>!['No','New'].includes(r.status)).length+')':'');
  $('hidden').textContent=hidden?'Back to list':'Show hidden';
  const rows=[...byId.values()].filter(j=>{
    const s=remembered.get(j.key)?.status;
    if(hidden)return s==='No'||handled.has(handledKey(j));
    if(saved)return s&&!['New','No'].includes(s);
    return !handled.has(handledKey(j))&&!j.archived&&!remembered.get(j.key)?.submitted&&s!=='No'&&!['Applied','Interview','Rejected','Offer'].includes(s)
  });
  const old=category.value;category.replaceChildren();
  const regionRows=rows.filter(j=>!region.value||j.region===region.value);
  const count=k=>regionRows.filter(j=>inGroup(j,k)).length;
  for(const [k,v] of Object.entries(groupNames))category.add(new Option(v+' · '+count(k),k));
  if(old)category.value=old;
  if(!saved&&!hidden&&report.stale&&category.value==='matches'&&!rows.some(j=>j.group==='matches')&&rows.some(j=>j.group==='check')){
    category.value='check';$('title').textContent='Verify these leads'
  }
  category.hidden=region.hidden=saved||hidden;
  let shown=saved||hidden?rows:regionRows.filter(j=>inGroup(j,category.value));
  const quick=$('shortcuts');quick.hidden=saved||hidden;quick.replaceChildren();
  if(!saved&&!hidden){
    for(const [k,label] of Object.entries(shortcuts)){
      const selected=category.value===k;
      const b=btn(label+' · '+count(k),()=>{category.value=selected?'matches':k;render()});
      b.setAttribute('aria-pressed',String(selected));quick.append(b)
    }
    if(shortcuts[category.value])$('title').textContent=({next:'Next applications',fresh:'New to board',soon:'Near-term starts',free:'Jobs with no rent',travel:'Travel crews',cash:'Fast local pay'})[category.value];
    if(['next','fresh'].includes(category.value))shown.sort((a,b)=>b.discovered-a.discovered||((a.addition??1000)-(b.addition??1000))||b.score-a.score);
    if(category.value==='cash'){const speed=j=>j.pay_timing==='daily'?0:j.pay_timing==='weekly'?1:2;shown.sort((a,b)=>speed(a)-speed(b)||Number(!!b.soon)-Number(!!a.soon)||b.score-a.score)}
    if(category.value==='travel')shown.sort((a,b)=>Number(b.lodging_mode==='paid_hotel')-Number(a.lodging_mode==='paid_hotel')||b.score-a.score);
  }
  rememberView();
  const info=$('trackerInfo');info.hidden=!saved||hidden;info.replaceChildren();
  if(saved&&!hidden){
    const tracked=shown.map(j=>remembered.get(j.key));
    if(!owner)info.append(btn('Sign in for your private tracker',()=>login(),'primary'));
    else{
      for(const [k,label] of Object.entries(savedViews)){
        const n=k==='saved'?tracked.length:tracked.filter(r=>trackedView(r)===k).length;
        const b=btn(label+' · '+n,()=>{savedView=k;render()});
        b.setAttribute('aria-pressed',String(k===savedView));info.append(b)
      }
      if(savedView!=='saved')shown=shown.filter(j=>trackedView(remembered.get(j.key))===savedView);
      if(savedView==='mail'&&shown.length)info.append(link('Open Gmail drafts ↗','https://mail.google.com/mail/u/0/#drafts'));
      $('title').textContent=savedView==='saved'?'Your job tracker':savedViews[savedView]
    }
    shown.sort((a,b)=>String(remembered.get(b.key).date||'').localeCompare(String(remembered.get(a.key).date||'')))
  }
  $('summary').textContent=hidden?'Hidden jobs':saved?(owner?({forms:'Review before applying',mail:'Check Sent before sending',receipts:'Applications with receipts'}[savedView]||'Private tracker'):'Saved on this phone'):
    category.value==='next'?'Latest additions · check before reapplying':
    category.value==='fresh'?'Added in the last 7 days · local and relocation':
    category.value==='soon'?'ASAP or within 14 days · confirm room':
    category.value==='free'?'Advertised zero rent · verify move-in':
    category.value==='travel'?'Check first night and gaps in work':
    category.value==='cash'?'Recent local jobs with quick start or advertised frequent pay · confirm first deposit':
    category.value==='remote'?'Source links · check US eligibility':category.value==='employer'?'Verify eligibility, rent and pay':category.value==='check'?'Verify the role, pay and housing':category.value==='later'?'Starts more than 30 days out':category.value==='local'?'Near Indianapolis':shown.length+' ranked · '+(shown.some(j=>j.monthly_rent===0)?'no-rent leads first':'housing unconfirmed');
  const list=$('listing');list.replaceChildren();
  if(!saved&&shown.length){
    const selectable=hidden?shown.filter(j=>handled.has(handledKey(j))):shown;
    if(selectable.length){info.hidden=false;info.append(btn(hidden?'Restore several':'Clear handled jobs',()=>manageList(selectable,hidden),'lite'))}
  }
  for(const j of shown)list.append(card(j));
  if(!shown.length){
    const help=el('p',hidden?'No hidden jobs.':saved?(owner&&savedView!=='saved'?'No records in this view. Select All to see other saved jobs.':owner?'Tap Maybe or prepare a draft to keep a job here.':'Your private applications appear after sign-in.'):
      !report.updated?'Waiting for the first report. The board will retry automatically.':'No jobs match these filters.','dim');
    const empty=box('box',help);
    if(!saved&&!hidden&&report.updated){
      const next=Object.keys(groupNames).find(k=>k!==category.value&&count(k));
      if(next)empty.append(btn('View '+groupNames[next].toLowerCase(),()=>{category.value=next;render()},'link'));
      if(region.value)empty.append(btn('Search all regions',()=>{region.value='';render()},'link'))
    }
    list.append(empty)
  }
  const x=$('extras');x.replaceChildren();
  if(saved){
    if(owner&&[...remembered.values()].some(r=>r.device))x.append(btn('Sync phone saves',syncPhone,'lite'));
    x.append(btn('Export my tracked jobs',()=>download('new-life-jobs.json',JSON.stringify([...remembered.values()],null,2),'application/json')));
    for(const j of owner?.legacy||[])x.append(detail('Earlier Company draft · '+j.title,el('pre',j.draft)))
  }
  if(!saved&&!hidden)x.append(btn('Search coverage & source status',coverage,'link'))
}
function card(j){
  const a=el('article'),r=remembered.get(j.key);
  const bad=j.archived||j.group==='check'||j.group==='later'||j.group==='employer';
  const label=r?.submitted?r.status:r&&trackedView(r)==='mail'?'Gmail draft':r?.has_packet&&r.status==='Draft'?'Form draft':j.archived?'Saved earlier · recheck':r?.status&&r.status!=='New'?r.status:
    j.group==='remote'?j.source:j.group==='later'?j.start:j.group==='check'?'Verify first':j.tier||'Review';
  a.append(box('line',el('span',label,'tag'+(bad?' warn':'')),Number.isFinite(j.score)?el('span',j.score+' / 100','score'):null),
    box('',el('h2',j.title),el('p',j.company+' · '+(j.location||'Location unknown'),'employer')));
  const facts=(value,sub)=>box('',value,el('small',sub));
  if(r?.submitted&&!hidden){
    const note=box('receipt',el('p','Receipt recorded · '+dateText(r.submitted)));
    if(r.follow_up)note.append(el('p','Suggested follow-up · '+new Date(r.follow_up+'T12:00:00').toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})));
    a.append(note);
    if(r.status==='Applied')a.append(btn('Copy follow-up',()=>followUp(j),'lite'));
    a.append(btn('Update status',()=>track(j),'primary'));
    if(j.url)a.append(link('View employer ↗',j.url,'btn'));
    if(r.has_packet)a.append(btn('Review draft',()=>prepare(j,true),'lite'));
    return a
  }
  if(r?.job?.draft_subject&&!hidden&&trackedView(r)==='mail'){
    a.append(el('p','Saved in Gmail. Check Sent before sending a draft. Record confirmation after applying.','dim'),
      link('Find draft in Gmail ↗','https://mail.google.com/mail/u/0/#search/'+encodeURIComponent('in:drafts subject:"'+r.job.draft_subject+'"'),'btn primary'));
  }
  if(!j.archived||j.pay||j.housing)a.append(box('facts',facts(j.pay||'Check pay',j.payroll||'Posted pay'),facts(lodgingLabels[j.lodging_mode]||(j.monthly_rent!=null?dollars(j.monthly_rent)+'/mo':j.remote?'Remote':j.housing_signal?'Check rent':'Unknown'),j.lodging_mode?'While on assignment':j.remote?'Work location':j.group==='employer'?'Rent after discount':'Staff rent estimate')));
  if(j.lodging_mode)a.append(el('p',j.lodging_mode==='paid_hotel'?'Confirm who pays at check-in and where you stay between assignments.':'Upfront hotel costs may be yours. Check reimbursement timing.','warn'));
  if(owner?.budget&&j.hourly&&Number.isFinite(j.monthly_rent)){
    const prefs={...owner.budget,...local('newlife.costs',{})};
    const bills=['truck','fuel','insurance','food','phone','other'].map(k=>prefs[k]);
    if(bills.every(Number.isFinite)&&prefs.take>0&&prefs.take<=100){
      const left=j.hourly*35*(52/12)*prefs.take/100-j.monthly_rent-(j.parking||0)-bills.reduce((a,b)=>a+b,0);
      a.append(el('p',dollars(left)+'/mo left at 35 hrs/wk · estimate before unlisted costs','tag'))
    }
    if([prefs.due,prefs.days,prefs.daily,prefs.extra,prefs.reserve,prefs.cash,j.fees].every(Number.isFinite)){
      const gap=prefs.due+prefs.days*prefs.daily+prefs.extra+prefs.reserve+j.fees-prefs.cash;
      if(gap>0)a.append(el('p',dollars(gap)+' short if fees are due before payday, before rent.','warn'))
    }
  }
  if(j.posting_seen)a.append(el('small','Employer page checked · '+dateText(j.posting_seen)));
  if(j.recheck_required)a.append(el('p','Recheck this posting with the employer before making plans.','warn'));
  if(j.local_cash)a.append(el('p',j.pay_timing==='daily'?'Same/next-day pay advertised · confirm first deposit':j.pay_timing==='weekly'?'Weekly pay advertised · confirm first deposit':'Fast start indicated · confirm first payday','tag'));
  if(j.housing)a.append(el('p',j.housing,'housing'));
  if(!j.housing&&!j.remote&&j.group!=='local')a.append(el('p','Employer housing needs confirmation.','dim'));
  if(!j.start&&!j.permanent&&!j.deadline&&j.group==='matches')a.append(el('p','Confirm start, hours and day-one availability.','smaller'));
  if(j.start||j.permanent||j.deadline)a.append(el('p',[j.permanent?'Year-round':'',j.start?'Start '+j.start:'',j.deadline?'Apply by '+j.deadline:''].filter(Boolean).join(' · '),'smaller'));
  if(j.archived)a.append(el('p','This job is outside the current feed. Confirm it is still open.','warn'));
  const more=[];
  if(j.terms||j.description)more.push(el('p',j.terms||j.description));
  if(j.requirements)more.push(el('p',j.requirements));
  if(j.missing?.length)more.push(el('p','Confirm with employer — '+j.missing.join(', '),'warn'));
  if(j.breakdown)more.push(el('p',Object.entries(j.breakdown).map(([k,v])=>k+' '+v).join(' · ')+'. Verification caps may apply.','smaller'));
  if(j.checked)more.push(el('small',(j.remote?'Imported ':'Checked ')+j.checked+' · '+j.source));
  const src=link('Posting source ↗',j.source_url),hs=link('Housing terms ↗',j.housing_url);
  if(src)more.push(src);if(hs&&j.housing_url!==j.source_url)more.push(hs);
  more.push(btn('Check budget for this job',()=>budget(j),'lite'),btn('Copy questions for employer',()=>question(j)));
  if(!owner)more.push(btn('Write a letter manually',()=>manualLetter(j)));
  if(r||owner)more.push(btn('Update application status',()=>track(j)));
  a.append(detail('Details & costs',...more));
  const direct=link(j.remote?'Open '+j.source+' ↗':'Employer ↗',j.url,r?.has_packet&&tab==='saved'?'btn':'btn primary');
  if(hidden&&handled.has(handledKey(j)))a.append(btn('Restore job',()=>{const remaining=[...handled].filter(k=>k!==handledKey(j));if(put(clearKey,remaining)){handled=new Set(remaining);render()}},'lite'));
  else if(hidden)a.append(btn('Restore job',()=>decide(j,r.submitted?'Applied':r.has_packet||r.job?.draft_subject?'Draft':'New'),'lite'));
  else{
    a.append(box('action',direct,r?.job?.draft_subject?btn('Status',()=>track(j)):btn(r?.status==='Maybe'?'Saved ✓':'Maybe',()=>decide(j,'Maybe')),btn('No',()=>decide(j,'No'))));
    if(!r?.job?.draft_subject)a.append(btn(r?.has_packet?'Review draft':'Prepare application',()=>prepare(j,!!r?.has_packet),r?.has_packet&&tab==='saved'?'primary':'lite'))
  }
  return a
}
function coverage(){
  const feeds=Object.entries(report.employer_feeds||{}).map(([k,v])=>el('p',k+' · '+v+' jobs scanned','smaller'));
  const sources=report.sources.map(s=>el('p',s.source+' · '+s.last_result+(s.source==='filler'?'':' · '+s.records+' records')+' · '+dateText(s.last_run),'smaller'));
  const ul=el('ul');
  for(const [r,n] of Object.entries(report.regions))ul.append(el('li',r+' · '+(report.coverage.includes(r)?n+' retained':'not searched this cycle')));
  modal('Search coverage',el('p','Last scout report · '+dateText(report.updated)),ul,
    el('p',(report.regional_received||0)+' regional records · '+Object.values(report.employer_feeds||{}).reduce((a,b)=>a+b,0)+' employer records · '+(report.remote_received||0)+' remote records checked separately. '+(report.rejected||0)+' filtered · '+(report.duplicates||0)+' repeated.','dim'),
    el('p',(report.postings_found||0)+' individual postings matched the employer page within five hours. Confirm housing, timing and hours before making plans.','dim'),
    el('h3','Connections'),el('p','Finder via '+report.via+' · checked '+dateText(report.checked),'smaller'),...sources,...feeds,
    el('p','The national scout is scheduled every two hours. The financial review is scheduled at 8 am Eastern. The board checks for reports every few minutes.','dim'),
    el('p','Pause stops Company imports. Scheduled searches run separately.','dim'),
    owner?btn(report.engine==='paused'?'Resume imports':'Pause imports',async()=>{
      const next=report.engine==='paused'?'running':'paused';
      const d=await api('engine',{action:next});report.engine=d.engine;closeModal();render();say('Imports '+d.engine)
    }):null)
}
function login(after){
  const [l,i]=input('One-time code or Filler worker token','','password');i.autocomplete='one-time-code';
  const go=btn('Sign in',async()=>{
    if(!i.value.trim())return say('Enter your code.');
    await api('login',{code:i.value.trim()});i.value='';await workspace();closeModal();
    if(after)await after();else say('Private workspace connected.')
  },'primary');
  i.onkeydown=e=>{if(e.key==='Enter')go.click()};
  modal('Connect this phone',el('p','Sign in to use your private résumé, prepare drafts and sync the tracker. The session lasts 30 days.','dim'),l,go,
    el('p','If your code expired or was used, sign in with WORKER_TOKEN from your Filler service.','smaller'));
  i.focus()
}
async function account(){
  if(!owner)return login();
  const p=await api('profile'),fields={},nodes=[];
  for(const [k,title] of Object.entries({first_name:'First name',last_name:'Last name',phone:'Phone',email:'Email',current_city:'City',current_state:'State',education:'Education',professional_summary:'Summary'})){
    const [l,i]=input(title,k==='professional_summary'?p.resume?.[k]:p.applicant?.[k],k==='professional_summary'?'textarea':'text');
    fields[k]=i;nodes.push(l)
  }
  modal('Private profile',el('p','Review these details before using a draft. Changes apply to newly generated drafts.','dim'),...nodes,
    btn('Save profile',async()=>{await api('profile',Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,n.value])),'PUT');closeModal();say('Profile saved.')},'primary'),
    btn('Sign out',async()=>{await api('logout',{});owner=null;closeModal();setTab('search')}))
}
async function decide(j,status,confirmation=''){
  const k=j.key;
  if(owner){
    await api('decision',{key:k,job:j,status,confirmation});await workspace()
  }else{
    phone[k]={job:j,status,key:k,date:new Date().toISOString(),device:true};
    put('newlife.decisions',phone);render()
  }
  closeModal();say((status==='No'?'Hidden. Use Show hidden to restore.':status==='New'?'Restored.':'Saved.')+(!owner?' On this phone.':''))
}
async function syncPhone(){
  let n=0;
  for(const r of remembered.values()){
    if(!r.device||!['Maybe','No','New','Saved','Rejected','Interview','Offer'].includes(r.status))continue;
    await api('decision',{job:r.job,key:r.key,status:r.status});n++
  }
  await workspace();say(n+' phone records synced. Prior applications require confirmation.')
}
function track(j){
  if(!owner)return login(()=>track(j));
  const select=el('select');select.setAttribute('aria-label','Status');
  for(const k of ['Saved','Maybe','Applied','Interview','Offer','Rejected','No'])select.add(new Option(k,k));
  const s=remembered.get(j.key)?.status;
  if([...select.options].some(o=>o.value===s))select.value=s;
  const [l,i]=input('Employer confirmation if applied');
  modal('Track '+j.title,select,l,el('p','Record an application only after the employer confirms receipt. No application is sent from here.','dim'),
        btn('Update tracker',()=>decide(j,select.value,i.value),'primary'))
}
async function prepare(j,saved=false){
  if(!owner)return login(()=>prepare(j,saved));
  modal('Application draft',el('p','Preparing your private packet…'));
  const p=await api('packet',saved?{key:j.key}:{key:j.key,job:j});
  if(!$('modal').open)return;
  showPacket(j,p);await workspace()
}
async function copy(text,button){
  try{await navigator.clipboard.writeText(text)}
  catch{
    const area=el('textarea');area.value=text;$('content').append(area);area.select();
    if(!document.execCommand('copy')){say('Select and copy the highlighted text.');return false}
    area.remove()
  }
  if(button){button.classList.add('current');button.querySelector('strong').textContent='Copied ✓'}
  else say('Copied.');
  return true
}
function fieldHelper(j){
  const [label,question]=input('Paste the employer’s field or question');
  question.maxLength=500;
  const result=box('field-result');
  result.setAttribute('aria-live','polite');
  let request=0;
  question.addEventListener('input',()=>{request++;result.replaceChildren()});
  const lookup=btn('Find my answer',async()=>{
    const text=question.value.trim();if(!text)return say('Paste a single form question.');
    const started=++request;
    result.replaceChildren(el('p','Checking your private profile…','dim'));
    try{
      const {status,value}=await api('answer',{job:j,question:text});
      if(started!==request)return;
      if(status==='matched'&&value){
        const [answerLabel,answer]=input('Review or edit before copying',value,'textarea');
        result.replaceChildren(answerLabel,btn('Copy answer',()=>copy(answer.value),'primary'))
      }else result.replaceChildren(el('p',status==='sensitive'?'This is a personal screening question. Answer it yourself.':'No reliable answer found. Please enter this one yourself.','warn'));
    }catch(e){if(started===request)result.replaceChildren(el('p',e.message+' You can still use the copy list below.','warn'))}
  },'primary');
  return detail('Find an answer for any form field',el('p','Paste one question at a time. Answers come from your saved profile; no submission or AI charges.','dim'),label,lookup,result)
}
function showPacket(j,p){
  const pairs=Object.entries(p.copy||{});
  const buttons=pairs.map(([title,text],idx)=>{
    const b=btn('',async()=>{
      if(!await copy(text,b))return;const next=buttons[idx+1];
      if(next){next.classList.add('current');next.scrollIntoView({block:'center',behavior:'smooth'});next.focus({preventScroll:true})}
    },'copy');
    b.append(el('strong','Copy '+title),el('small',text));return b
  });
  const documentView=(name,text)=>{
    const [l,i]=input(name+' · edit before copying',text,'textarea');
    return detail(name,l,box('action',btn('Copy',()=>copy(i.value)),btn('Save text',()=>download(name+'.txt',i.value)),btn('Print / PDF',()=>{modal(name,el('pre',i.value),btn('Print / Save PDF',()=>window.print()),btn('Back',()=>showPacket(j,p)))})))
  };
  modal(j.title,el('p',j.company+' · Draft only','tag'),el('p',(p.review||[]).join(' '),'warn'),
    link('Open employer site ↗',j.url,'btn primary'),documentView('Cover letter',p.letter),documentView('Resume',p.resume),
    el('p','Document edits stay in this view. Save the text before closing.','smaller'),
    fieldHelper(j),el('h3','Tap to copy'),...buttons,
    detail('More answers',...(owner?.answers||[]).map(a=>btn(a.question,()=>copy(a.answer)))),
    btn('Regenerate from current profile',()=>prepare(j,false)),btn('Update status',()=>track(j),'lite'))
}
function followUp(j){
  const text='Hi, I’m following up on my application for the '+j.title+' position at '+j.company+'. I’m available to interview and can travel for work. Is the position still open, and what would the next step be? Thank you.';
  modal('Follow up',el('p',text),btn('Copy message',()=>copy(text),'primary'),el('p','Review before sending. New Life does not send this message.','dim'))
}
function question(j){
  const text='Hi, I’m interested in the '+j.title+' role at '+j.company+'. Is it still open? Can you confirm the starting pay, guaranteed weekly hours, earliest start and first payday? '+(j.group==='local'?'Is the exact shift eligible for same-day or next-day pay, and what documents or onboarding steps are required?':j.remote?'Is this role open to Indiana residents and is training paid?':j.lodging_mode?
   'Do you book and pay for lodging from the first night, including weekends and gaps between projects? Would I need a card or deposit? How are travel time, fuel, truck parking and meals covered?':
   'Is a room available from day one? What would I pay before my first check, including deposits, rent and utilities? Can rent come out of payroll, and is truck parking available?');
  modal('Ask before committing',el('p',text),btn('Copy questions',()=>copy(text),'primary'),link('Employer ↗',j.url))
}
function download(name,text,type='text/plain'){
  const a=el('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2500)
}
function manualLetter(j){
  const [l,n]=input('Name'),[l2,s]=input('Relevant experience','','textarea');
  modal('Local letter',l,l2,btn('Create letter',()=>{
    const [lab,t]=input('Review before using','Dear Hiring Team,\n\nI am applying for the '+j.title+' position at '+j.company+'. '+s.value+'\n\nI welcome the opportunity to discuss this role.\n\nSincerely,\n'+n.value,'textarea');
    modal('Local letter',lab,btn('Copy letter',()=>copy(t.value),'primary'))
  },'primary'))
}
function manual(){
  const fields={},nodes=[];
  for(const [k,title] of Object.entries({title:'Job title',company:'Employer',location:'City, state',url:'Employer link',pay:'Pay',housing:'Housing terms',description:'Job details'})){
    const [l,i]=input(title,'',k==='description'?'textarea':'text');fields[k]=i;nodes.push(l)
  }
  modal('Evaluate another job',...nodes,btn('Evaluate',async()=>{
    const body=Object.fromEntries(Object.entries(fields).map(([k,i])=>[k,i.value.trim()]));
    if(!body.title||!body.company)return say('Enter a title and employer.');
    const r=await fetch('/score',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!r.ok)return say('Check the form and link.');
    const d=await r.json();
    if(!d.job)return say(d.reasons.join(' · '));
    modal('Manual review',card(d.job))
  },'primary'),link('Browse housing jobs ↗','https://www.coolworks.com/jobs-with-housing'))
}
function budget(job=null){
  const prefs={take:80,days:14,...owner?.budget,...local('newlife.costs',{})};
  const b={},monthly=box('grid'),arrival=box('grid'),pay=box('grid'),result=box('details'),upfront=box('warn');
  const add=(parent,k,title,v)=>{
    const [l,i]=input(title,Number.isFinite(v)?Math.round(v*100)/100:'','number');
    b[k]=i;parent.append(l);i.oninput=update
  };
  const value=k=>b[k].value.trim()===''||!b[k].validity.valid?null:Number(b[k].value);
  const bills={truck:'Truck',insurance:'Insurance',phone:'Phone',food:'Food',fuel:'Fuel',other:'Other bills'};
  const until={cash:'Arrival cash limit',reserve:'Emergency reserve',days:'Days to first check',due:'Bills due by payday',daily:'Daily food & fuel',extra:'Other setup costs'};
  add(pay,'wage','Hourly pay',job?.hourly);add(pay,'take','Take-home %',prefs.take);
  add(pay,'rent','Monthly rent',job?.monthly_rent);add(pay,'utilities','Utilities & parking',job?.parking);
  for(const [k,title] of Object.entries(bills))add(monthly,k,title,prefs[k]);
  for(const [k,title] of Object.entries(until))add(arrival,k,title,prefs[k]);
  add(arrival,'deposit','Deposit & fees',job?.fees);add(arrival,'early','Rent due upfront',null);
  function update(){
    result.replaceChildren();
    const w=value('wage'),take=value('take'),rent=value('rent'),u=value('utilities'),costs=Object.keys(bills).map(value);
    if(!w||!take||take>100||rent==null||costs.includes(null)){
      result.append(el('p','Enter pay, rent, take-home percentage and all monthly bills for an estimate.','dim'))
    }else{
      const fixed=costs.reduce((a,x)=>a+x,0)+rent+(u??0);
      const t=el('table');
      const tr=(items,tag='td')=>{const row=el('tr');for(const x of items)row.append(el(tag,x));t.append(row)};
      tr(['Hours/wk','Left/wk','Left/mo'],'th');
      for(const h of [30,35,40]){
        const left=h*w*take/100*52/12-fixed;
        tr([h,dollars(left*12/52),dollars(left)])
      }
      result.append(t,el('small',(u===null?'Before unknown utilities and parking. ':'')+'Assumes paid work every week at the entered rate. Unpaid breaks reduce savings.'))
    }
    const inputs=Object.keys(until).map(value);
    const [cash,reserve,days,due,daily,extra]=inputs;
    if(inputs.includes(null)||!days||!Number.isInteger(days))upfront.textContent='Enter every arrival cost and whole days through payday. Travel is separate.';
    else{
      const deposit=value('deposit'),early=value('early');
      const total=reserve+due+days*daily+extra+(deposit??0)+(early??0),left=cash-total;
      const missing=[deposit===null?'deposit and fees':'',early===null?'first rent':''].filter(Boolean);
      upfront.textContent=(missing.length?'At least ':'Estimated ')+dollars(total)+' including reserve. '+
        (left<0?dollars(-left)+' short.':dollars(left)+' left.')+(missing.length?' Still missing '+missing.join(' and ')+'.':' Confirm the terms in writing.')
    }
  }
  update();
  const description=job?[job.title,job.housing].filter(Boolean).join(' · '):'Use the job’s Details & costs button to bring in posted pay and rent.';
  modal('Relocation budget',el('p',description),el('p','Estimates only. Check the low wage, high rent, actual bill dates and all charges. Leave unknown costs blank.','dim'),
    el('h3','Cash through payday'),upfront,el('p','Travel is separate. Only enter zero for payroll rent if no rent is due upfront.','smaller'),arrival,
    el('h3','Monthly scenarios'),pay,result,
    detail('Monthly bills',monthly),el('p','The sample take-home rate and two-week wait are assumptions. No hours or first payday are guaranteed.','dim'),
    btn('Save budget defaults on this phone',()=>{
      put('newlife.costs',Object.fromEntries([...Object.keys(bills),...Object.keys(until),'take'].map(k=>[k,value(k)])));
      closeModal();say('Budget defaults saved.')
    },'primary'),owner?null:btn('Sign in for your estimates',()=>login(()=>budget(job))))
}
$('searchTab').onclick=()=>setTab('search');
$('savedTab').onclick=()=>setTab('saved');
$('budgetTab').onclick=()=>budget();
$('add').onclick=manual;
$('refresh').onclick=()=>load();
$('account').onclick=()=>account().catch(e=>say(e.message));
$('coverage').onclick=coverage;
$('hidden').onclick=()=>{hidden=!hidden;render()};
category.onchange=region.onchange=render;
region.onchange=()=>{
  const inRegion=report.jobs.filter(j=>!region.value||j.region===region.value);
  if(!inRegion.some(j=>inGroup(j,category.value)))category.value=inRegion[0]?.group||'matches';render()
};
load();workspace().catch(()=>{owner=null;render()});
setInterval(()=>{if(!document.hidden&&!$('modal').open)load()},180000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!$('modal').open)load()});

/* Indiana claim preparation. No claimant identifiers or server writes. */
function indianaClaim(){
  const dwd='https://www.in.gov/dwd/indiana-unemployment/';
  const key='nl.indiana.v1';
  const state=local(key,{});
  const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Indiana/Indianapolis'}).format(new Date());
  function sunday(date){
    const d=new Date(date+'T12:00Z');
    d.setUTCDate(d.getUTCDate()-d.getUTCDay());return d.toISOString().slice(0,10)
  }
  function plus(date,n){
    const d=new Date(date+'T12:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)
  }
  function check(id,title){
    const b=el('button','','lite');b.type='button';
    function paint(){b.textContent=(state[id]?'✓  ':'○  ')+title;b.setAttribute('aria-pressed',String(!!state[id]))}
    b.onclick=()=>{state[id]=!state[id];if(!put(key,state))state[id]=!state[id];paint()};paint();return b
  }
  const phone=el('a','Call Indiana DWD · 800-891-6499','btn lite');phone.href='tel:+18008916499';
  const weekly=box('details');
  function week(start){
    const id=key+'.'+start, rows=local(id,[]);
    const [dateLabel,date]=input('Date completed',start===sunday(today)?today:start,'date');
    date.min=start;date.max=plus(start,6)>today?today:plus(start,6);
    const fields=['Activity and employer','Location','Contact name, phone, email or link'].map(t=>input(t));
    const list=box('details');
    function renderRows(){
      list.replaceChildren(el('strong',rows.length+' activities logged'));
      rows.forEach((r,i)=>list.append(detail(r[0]+' · '+r[1],el('p',r.slice(2).join(' · ')),btn('Remove entry',()=>{
        if(confirm('Remove this entry from this browser?')&&put(id,rows.filter((_,n)=>n!==i))){rows.splice(i,1);renderRows()}
      }))));
    }
    renderRows();
    const next=btn('Next week',()=>week(plus(start,7)),'lite');next.disabled=start>=sunday(today);
    weekly.replaceChildren(el('h3',start+' – '+plus(start,6)),box('action',btn('Previous week',()=>week(plus(start,-7)),'lite'),next),
      list,dateLabel,...fields.map(f=>f[0]),btn('Log completed activity',()=>{
        const row=[date.value,...fields.map(f=>f[1].value.trim())];
        if(!date.checkValidity()||row.some(x=>!x))return say('Complete all fields using a date in this week through today.');
        if(rows.some(r=>JSON.stringify(r)===JSON.stringify(row)))return say('This entry is already saved.');
        if(put(id,[...rows,row])){rows.push(row);fields.forEach(f=>f[1].value='');renderRows();say('Activity saved in this browser.')}
      },'primary'),btn('Download week as text',()=>{
        download('work-search-'+start+'.txt',['Week of '+start+' through '+plus(start,6),'Date | Activity and employer | Location | Contact',...rows.map(r=>r.join(' | '))].join('\n'))
      },'lite'),el('p','Voucher window for this week opens '+plus(start,7)+' and closes '+plus(start,13)+' at 8:59 p.m. Eastern. Check Uplink for your available weeks.','dim'),
      check('voucher'+start,'I filed this week’s voucher in Uplink'));
  }
  week(sunday(today));
  modal('Indiana unemployment',
    el('p','File promptly. This checklist cannot submit a claim or determine eligibility. Enter ID, Social Security and payment details only on the state site.'),
    link('Open Indiana DWD · File or resume ↗',dwd+'file/','btn primary'),
    el('p','Progress and activity entries stay in this browser on this device. Download a copy each week. Clearing site data erases your records.','dim'),
    el('h3','First claim'),
    check('contact','Email, phone, address and valid ID ready'),
    check('work','Employer name, mailing address, phone and dates ready'),
    check('reason','Last day and reason work stopped verified'),
    detail('Help with the separation question',el('p','Use the facts you can verify. Include your last shift, what the employer said, your attempts to get a schedule and any response. Keep texts and paystubs. If none of the choices fits, ask DWD before choosing.')),
    detail('No reliable mailing address?',el('p','Ask DWD what to use for your residence and mailing address if you have no permanent address. Call weekdays 8 a.m. to 4:30 p.m. Eastern.'),phone),
    check('filed','I submitted my initial claim in Uplink'),
    el('h3','Weekly work search'),
    el('p','Complete at least two qualifying activities each week unless DWD grants a waiver. Log actual activities, including submitted applications. Keep records for six months.'),
    el('p','Check Uplink daily. Starting the week after applying, file weekly even while a decision is pending. Report earnings for the week worked.'),
    weekly,link('DWD work search rules ↗',dwd+'individuals/work-search','btn lite'),
    link('Official work search log PDF ↗','https://www.in.gov/dA/194d8c26e2/Work-Search-Activity-Log.pdf?language_id=1','btn lite'));
}
$('alert').before(btn('Indiana unemployment ↗',indianaClaim,'slim'));
if(initialView==='unemployment')indianaClaim();

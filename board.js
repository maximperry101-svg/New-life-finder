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
const groupNames={matches:'Best matches',check:'Verify first',later:'Later starts',employer:'Employer feeds',remote:'Remote leads',local:'Local backup'};
let report={jobs:[],regions:{},coverage:[],sources:[],errors:[]},owner=null,tab='search',hidden=false;
let previous=local('newlife.jobs',[]);if(!Array.isArray(previous))previous=[];
let phone=local('newlife.decisions',{}),byId=new Map(),live=new Map(),remembered=new Map();
const category=$('category'),region=$('region');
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
  tab=t;hidden=false;region.value='';render()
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
    if(hidden)return s==='No';
    if(saved)return s&&!['New','No'].includes(s);
    return !j.archived&&s!=='No'&&!['Applied','Interview','Rejected','Offer'].includes(s)
  });
  const old=category.value;category.replaceChildren();
  const regionRows=rows.filter(j=>!region.value||j.region===region.value);
  for(const [k,v] of Object.entries(groupNames))category.add(new Option(v+' · '+regionRows.filter(j=>j.group===k).length,k));
  if(old)category.value=old;
  if(!saved&&!hidden&&report.stale&&category.value==='matches'&&!rows.some(j=>j.group==='matches')&&rows.some(j=>j.group==='check')){
    category.value='check';$('title').textContent='Verify these leads'
  }
  category.hidden=region.hidden=saved||hidden;
  const shown=saved||hidden?rows:regionRows.filter(j=>j.group===category.value);
  $('summary').textContent=hidden?'Hidden jobs':saved?(owner?'Private tracker':'Saved on this phone'):
    category.value==='remote'?'Source links · check US eligibility':category.value==='employer'?'Verify eligibility, rent and pay':category.value==='check'?'Verify the role, pay and housing':category.value==='later'?'Starts more than 30 days out':category.value==='local'?'Near Indianapolis':shown.length+' ranked · '+(shown.some(j=>j.monthly_rent===0)?'no-rent leads first':'housing unconfirmed');
  const list=$('listing');list.replaceChildren();
  for(const j of shown)list.append(card(j));
  if(!shown.length){
    const help=el('p',hidden?'No hidden jobs.':saved?'Tap Maybe or prepare a draft to keep a job here.':
      !report.updated?'Waiting for the first report. The board will retry automatically.':'No jobs match these filters.','dim');
    const empty=box('box',help);
    if(!saved&&!hidden&&report.updated){
      const next=Object.keys(groupNames).find(k=>k!==category.value&&regionRows.some(j=>j.group===k));
      if(next)empty.append(btn('View '+groupNames[next].toLowerCase(),()=>{category.value=next;render()},'link'));
      if(region.value)empty.append(btn('Search all regions',()=>{region.value='';render()},'link'))
    }
    list.append(empty)
  }
  const x=$('extras');x.replaceChildren();
  if(saved){
    if(!owner)x.append(btn('Sign in for saved drafts',()=>login(),'primary'));
    if(owner&&[...remembered.values()].some(r=>r.device))x.append(btn('Sync phone saves',syncPhone,'lite'));
    x.append(btn('Export my tracked jobs',()=>download('new-life-jobs.json',JSON.stringify([...remembered.values()],null,2),'application/json')));
    for(const j of owner?.legacy||[])x.append(detail('Earlier Company draft · '+j.title,el('pre',j.draft)))
  }
  if(!saved&&!hidden)x.append(btn('Search coverage & source status',coverage,'link'))
}
function card(j){
  const a=el('article'),r=remembered.get(j.key);
  const bad=j.archived||j.group==='check'||j.group==='later'||j.group==='employer';
  const label=j.archived?'Saved earlier · recheck':r?.status&&r.status!=='New'?r.status:
    j.group==='remote'?j.source:j.group==='later'?j.start:j.group==='check'?'Verify first':j.tier||'Review';
  a.append(box('line',el('span',label,'tag'+(bad?' warn':'')),Number.isFinite(j.score)?el('span',j.score+' / 100','score'):null),
    box('',el('h2',j.title),el('p',j.company+' · '+(j.location||'Location unknown'),'employer')));
  const facts=(value,sub)=>box('',value,el('small',sub));
  a.append(box('facts',facts(j.pay||'Check pay','Posted pay'),facts(j.monthly_rent!=null?dollars(j.monthly_rent)+'/mo':j.remote?'Remote':j.housing_signal?'Check rent':'Unknown',j.remote?'Work location':j.group==='employer'?'Rent after discount':'Staff rent estimate')));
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
  if(j.housing)a.append(el('p',j.housing,'housing'));
  if(!j.housing&&!j.remote)a.append(el('p','Employer housing needs confirmation.','dim'));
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
  const direct=link(j.remote?'Open '+j.source+' ↗':'Employer ↗',j.url,'btn primary');
  if(hidden)a.append(btn('Restore job',()=>decide(j,r.submitted?'Applied':r.has_packet?'Draft':'New'),'lite'));
  else{
    a.append(box('action',direct,r?.submitted?btn('Status',()=>track(j)):btn(r?.status==='Maybe'?'Saved ✓':'Maybe',()=>decide(j,'Maybe')),btn('No',()=>decide(j,'No'))));
    a.append(btn(r?.has_packet?'Review draft':'Prepare application',()=>prepare(j,!!r?.has_packet),'lite'))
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
    if(!document.execCommand('copy')){say('Select and copy the highlighted text.');return}
    area.remove()
  }
  if(button){button.classList.add('current');button.querySelector('strong').textContent='Copied ✓'}
  else say('Copied.')
}
function showPacket(j,p){
  const pairs=Object.entries(p.copy||{});
  const buttons=pairs.map(([title,text],idx)=>{
    const b=btn('',async()=>{
      await copy(text,b);const next=buttons[idx+1];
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
    el('h3','Tap to copy'),...buttons,
    detail('More answers',...(owner?.answers||[]).map(a=>btn(a.question,()=>copy(a.answer)))),
    btn('Regenerate from current profile',()=>prepare(j,false)),btn('Update status',()=>track(j),'lite'))
}
function question(j){
  const text='Hi, I’m interested in the '+j.title+' role at '+j.company+'. Is it still open? Can you confirm the starting pay, guaranteed weekly hours, earliest start and first payday? Is a room available from day one? What would I pay before my first check, including deposits, rent and utilities? Can rent come out of payroll, and is truck parking available?';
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
  if(!inRegion.some(j=>j.group===category.value))category.value=inRegion[0]?.group||'matches';render()
};
load();workspace().catch(()=>{owner=null;render()});
setInterval(()=>{if(!document.hidden&&!$('modal').open)load()},180000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!$('modal').open)load()});

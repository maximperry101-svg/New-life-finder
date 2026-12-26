
from fastapi import FastAPI
from pydantic import BaseModel
app = FastAPI(title="Build 2 - Finder + Matcher (free, rules only)")

REJECT = ["canada", "canadian resident", "software", "developer", "integrations",
          "sales representative", "commission only", "crypto", "forex"]
GOOD = {"painting":3,"painter":3,"maintenance":3,"facilities":3,"estimator":2,
        "handyman":2,"warehouse":1,"manufacturing":1,"housing":3,"apartment":3,
        "training":2,"certification":2,"lead":2,"crew":2,"coatings":2,"drywall":2}

class Job(BaseModel):
    title: str; company: str = ""; location: str = ""
    description: str = ""; pay: str = ""; url: str = ""

@app.get("/health")
def health(): return {"ok": True, "ai_calls": 0, "cost": "free"}

@app.post("/score")
def score(job: Job):
    text = f"{job.title} {job.company} {job.location} {job.description}".lower()
    hits = [w for w in REJECT if w in text]
    if hits:
        return {"verdict": "REJECT", "score": 0, "reasons": [f"blocked word: {h}" for h in hits]}
    score, reasons = 0, []
    for word, pts in GOOD.items():
        if word in text:
            score += pts; reasons.append(f"+{pts} {word}")
    verdict = "KEEP" if score >= 5 else ("MAYBE" if score >= 3 else "PASS")
    return {"verdict": verdict, "score": score, "reasons": reasons, "job": job}

from fastapi.responses import HTMLResponse

@app.get("/", response_class=HTMLResponse)
def home():
    return """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>New Life</title><style>
body{font:16px system-ui;background:#101827;color:#edf2f7;margin:0;padding:20px;max-width:760px;margin:auto}section{background:#1e293b;padding:18px;border-radius:12px;margin:16px 0}input,textarea,button,select{box-sizing:border-box;width:100%;padding:12px;margin:6px 0;font:inherit;border-radius:8px;border:1px solid #64748b}button{background:#a7f3d0;color:#10251d;font-weight:bold}textarea{min-height:100px}pre{white-space:pre-wrap}a{color:#a7f3d0}
</style></head><body><h1>New Life</h1><p>Find, evaluate, prepare and track applications. No paid AI calls.</p>
<section><h2>Automated opportunities</h2><p>Employer feeds refresh every six hours. Housing and costs require verification.</p><button onclick="loadOpportunities()">Refresh display</button><div id="opportunities"></div></section><section><h2>1. Find and evaluate</h2><a href="https://www.coolworks.com/jobs-with-housing" target="_blank" rel="noopener">Browse jobs with housing</a><p>Paste a listing below.</p>
<input id="title" placeholder="Job title"><input id="company" placeholder="Employer"><input id="location" placeholder="Location"><input id="pay" placeholder="Pay"><input id="url" placeholder="Employer application URL"><textarea id="description" placeholder="Job description and housing details"></textarea><button onclick="evaluateJob()">Evaluate job</button><pre id="result"></pre></section>
<section><h2>Relocation budget</h2><p>Enter confirmed costs, excluding separately funded travel. Unknown costs must not be treated as zero.</p><input id="deposit" type="number" min="0" placeholder="Housing deposit ($)"><input id="rent" type="number" min="0" placeholder="Housing until first paycheck ($)"><input id="days" type="number" min="0" placeholder="Days until first paycheck"><input id="daily" type="number" min="0" placeholder="Daily food, fuel and essentials ($)"><input id="other" type="number" min="0" placeholder="Other bills and setup ($)"><input id="reserve" type="number" min="0" placeholder="Emergency reserve ($)"><button onclick="budget()">Check $1,000 arrival budget</button><pre id="budgetResult"></pre></section><section><h2>2. Prepare application</h2><input id="name" placeholder="Your name"><textarea id="summary" placeholder="Your experience and qualifications"></textarea><button onclick="letter()">Generate cover letter</button><textarea id="draft" placeholder="Cover letter"></textarea><button onclick="copyLetter()">Copy letter</button></section>
<section><h2>3. Track applications</h2><select id="status"><option>Saved</option><option>Applied</option><option>Interview</option><option>Rejected</option><option>Offer</option></select><button onclick="saveJob()">Save / update job</button><div id="tracked"></div><button onclick="exportJobs()">Export backup</button><p>Records stay in this browser. No automatic submissions.</p></section>
<script>
const el=id=>document.getElementById(id);const job=()=>Object.fromEntries(['title','company','location','pay','url','description'].map(k=>[k,el(k).value]));
async function evaluateJob(){try{const r=await fetch('/score',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(job())});if(!r.ok)throw Error('Score unavailable');const x=await r.json();el('result').textContent=x.verdict+' | '+x.score+' points\\n'+x.reasons.join('\\n')}catch(e){el('result').textContent=e.message}}
function budget(){const fields=['deposit','rent','days','daily','other','reserve'].map(k=>el(k).value);if(fields.some(v=>v.trim()===''||!Number.isFinite(Number(v))||Number(v)<0)){el('budgetResult').textContent='Incomplete: verify every cost first.';return}const [d,r,n,p,o,e]=fields.map(Number);const total=d+r+n*p+o+e;el('budgetResult').textContent='Required: const j=job();el('draft').value=['Dear Hiring Team,','','I am applying for the '+j.title+' position at '+j.company+(j.location?' in '+j.location:'')+'.',el('summary').value,'','I am interested in relocation, employer-provided housing and paid training where available. Thank you for your consideration.','','Sincerely,',el('name').value].join('\\n')}
async function copyLetter(){try{await navigator.clipboard.writeText(el('draft').value)}catch(e){el('draft').select();document.execCommand('copy')}}
function records(){try{return JSON.parse(localStorage.getItem('newlife.jobs')||'[]')}catch(e){return []}}
function saveJob(){const j=job();if(!j.title||!j.company){alert('Enter title and employer');return}const a=records(),key=(j.title+'|'+j.company+'|'+j.location).toLowerCase();const i=a.findIndex(x=>x.key===key);const row={...j,key,status:el('status').value,date:new Date().toISOString()};if(i<0)a.push(row);else a[i]=row;localStorage.setItem('newlife.jobs',JSON.stringify(a));render()}
function render(){el('tracked').replaceChildren();for(const j of records()){const b=document.createElement('button');b.textContent=j.title+' — '+j.company+' | '+j.status;b.onclick=()=>{for(const k of ['title','company','location','pay','url','description','status'])el(k).value=j[k]||'';window.scrollTo(0,0)};el('tracked').append(b)}}
async function loadOpportunities(){const box=el('opportunities');try{const r=await fetch('/api/opportunities');const data=await r.json();box.replaceChildren();const info=document.createElement('p');info.textContent='Last scan: '+(data.updated||'starting')+' | '+data.jobs.length+' listings | '+data.errors.length+' source errors';box.append(info);const coverage=document.createElement('p');coverage.textContent=Object.entries(data.regions||{}).map(([k,v])=>k+': '+v).join(' | ');box.append(coverage);if(data.errors.length){const p=document.createElement('p');p.textContent=data.errors.join(' | ');box.append(p)}for(const j of data.jobs.slice(0,50)){const b=document.createElement('button');b.textContent=j.score+' / 100 | '+j.title+' — '+j.location+(j.housing_signal?' | housing mentioned':'');b.onclick=()=>{for(const k of ['title','company','location','pay','url','description'])el(k).value=j[k]||'';el('title').scrollIntoView()};box.append(b)}}catch(e){box.textContent='Feed unavailable'}}loadOpportunities();
function exportJobs(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(records(),null,2)],{type:'application/json'}));a.download='new-life-jobs.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}render();
</script></body></html>"""

import os, json, threading, time, re, html
from urllib.request import urlopen, Request
from datetime import datetime, timezone

# Public employer ATS feeds; configurable without code changes.
BOARDS = os.getenv("GREENHOUSE_BOARDS", "alterramountaincompany,under-canvas,aramark,delawarenorth,xanterra,pursuitcollection").split(",")
_snapshot = {"jobs": [], "errors": [], "updated": None}
_lock = threading.Lock()

def rank_listing(j):
    t = (j["title"]+" "+j["description"]).lower()
    housing = 30 if re.search(r"employee housing|staff housing|housing provided|housing available|on.site housing",t) and not re.search(r"housing (?:is )?not (?:available|provided)|no employee housing",t) else 0
    fit = 25 if re.search(r"maintenance|painter|painting|facilities|grounds|construction",t) else 12
    earnings = 10 if re.search(r"\$\s*\d+",t) else 0
    speed = 15 if re.search(r"immediate|start immediately|urgent",t) else 5
    stability = 10 if re.search(r"year.round|permanent",t) else 3
    return {"score":housing+fit+earnings+speed+stability,"housing_signal":bool(housing),"arrival_cost":"unverified","breakdown":{"housing":housing,"fit":fit,"earnings":earnings,"speed":speed,"stability":stability}}

def refresh_jobs():
    if not _lock.acquire(blocking=False): return
    try:
        jobs, errors, seen = [], [], set()
        for board in BOARDS:
            board=board.strip()
            if not re.fullmatch(r"[a-zA-Z0-9_-]+",board): continue
            try:
                endpoint="https://boards-api.greenhouse.io/v1/boards/"+board+"/jobs?content=true"
                with urlopen(Request(endpoint,headers={"User-Agent":"NewLifeFinder/3"}),timeout=20) as response:
                    data=json.load(response)
                for row in data.get("jobs",[]):
                    url=row.get("absolute_url","")
                    if not url.startswith("https://") or url in seen: continue
                    seen.add(url)
                    j={"title":row.get("title",""),"company":board,"location":row.get("location",{}).get("name",""),"description":html.unescape(re.sub(r"<[^>]+>"," ",html.unescape(row.get("content") or "")))[:16000],"pay":"","url":url}
                    j.update(rank_listing(j))
                    jobs.append(j)
            except Exception as e: errors.append(board+": "+str(e))
        for j in scout_rows(errors):
            if j["url"] not in seen:
                seen.add(j["url"])
                j.update(rank_listing(j))
                jobs.append(j)
        for j in jobs:
            j["region"]=region_for(j["location"])
        if jobs or not errors:
            _snapshot.update(jobs=sorted(jobs,key=lambda j:j["score"],reverse=True),errors=errors,updated=datetime.now(timezone.utc).isoformat())
        else:
            _snapshot.update(errors=errors)
    finally: _lock.release()

def scout_loop():
    while True:
        refresh_jobs()
        time.sleep(900 if _snapshot["errors"] and not _snapshot["jobs"] else 21600)

@app.on_event("startup")
def start_scout():
    threading.Thread(target=scout_loop,daemon=True).start()

@app.get("/api/opportunities")
def opportunities():
    result=dict(_snapshot)
    result['regions']={r:sum(j.get('region')==r for j in result['jobs']) for r in list(REGIONS)+['Unclassified']}
    return result
+total.toFixed(2)+' | '+(total<=1000?'Within budget; verify employer terms.':'Over budget by const j=job();el('draft').value=['Dear Hiring Team,','','I am applying for the '+j.title+' position at '+j.company+(j.location?' in '+j.location:'')+'.',el('summary').value,'','I am interested in relocation, employer-provided housing and paid training where available. Thank you for your consideration.','','Sincerely,',el('name').value].join('\\n')}
async function copyLetter(){try{await navigator.clipboard.writeText(el('draft').value)}catch(e){el('draft').select();document.execCommand('copy')}}
function records(){try{return JSON.parse(localStorage.getItem('newlife.jobs')||'[]')}catch(e){return []}}
function saveJob(){const j=job();if(!j.title||!j.company){alert('Enter title and employer');return}const a=records(),key=(j.title+'|'+j.company+'|'+j.location).toLowerCase();const i=a.findIndex(x=>x.key===key);const row={...j,key,status:el('status').value,date:new Date().toISOString()};if(i<0)a.push(row);else a[i]=row;localStorage.setItem('newlife.jobs',JSON.stringify(a));render()}
function render(){el('tracked').replaceChildren();for(const j of records()){const b=document.createElement('button');b.textContent=j.title+' — '+j.company+' | '+j.status;b.onclick=()=>{for(const k of ['title','company','location','pay','url','description','status'])el(k).value=j[k]||'';window.scrollTo(0,0)};el('tracked').append(b)}}
async function loadOpportunities(){const box=el('opportunities');try{const r=await fetch('/api/opportunities');const data=await r.json();box.replaceChildren();const info=document.createElement('p');info.textContent='Last scan: '+(data.updated||'starting')+' | '+data.jobs.length+' listings | '+data.errors.length+' source errors';box.append(info);for(const j of data.jobs.slice(0,50)){const b=document.createElement('button');b.textContent=j.score+' / 100 | '+j.title+' — '+j.location+(j.housing_signal?' | housing mentioned':'');b.onclick=()=>{for(const k of ['title','company','location','pay','url','description'])el(k).value=j[k]||'';el('title').scrollIntoView()};box.append(b)}}catch(e){box.textContent='Feed unavailable'}}loadOpportunities();
function exportJobs(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(records(),null,2)],{type:'application/json'}));a.download='new-life-jobs.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}render();
</script></body></html>"""

import os, json, threading, time, re, html
from urllib.request import urlopen, Request
from datetime import datetime, timezone

# Public employer ATS feeds; configurable without code changes.
BOARDS = os.getenv("GREENHOUSE_BOARDS", "alterramountaincompany,under-canvas,aramark,delawarenorth,xanterra,pursuitcollection").split(",")
_snapshot = {"jobs": [], "errors": [], "updated": None}
_lock = threading.Lock()

def rank_listing(j):
    t = (j["title"]+" "+j["description"]).lower()
    housing = 30 if re.search(r"employee housing|staff housing|housing provided|housing available|on.site housing",t) and not re.search(r"housing (?:is )?not (?:available|provided)|no employee housing",t) else 0
    fit = 25 if re.search(r"maintenance|painter|painting|facilities|grounds|construction",t) else 12
    earnings = 10 if re.search(r"\$\s*\d+",t) else 0
    speed = 15 if re.search(r"immediate|start immediately|urgent",t) else 5
    stability = 10 if re.search(r"year.round|permanent",t) else 3
    return {"score":housing+fit+earnings+speed+stability,"housing_signal":bool(housing),"arrival_cost":"unverified","breakdown":{"housing":housing,"fit":fit,"earnings":earnings,"speed":speed,"stability":stability}}

def refresh_jobs():
    if not _lock.acquire(blocking=False): return
    try:
        jobs, errors, seen = [], [], set()
        for board in BOARDS:
            board=board.strip()
            if not re.fullmatch(r"[a-zA-Z0-9_-]+",board): continue
            try:
                endpoint="https://boards-api.greenhouse.io/v1/boards/"+board+"/jobs?content=true"
                with urlopen(Request(endpoint,headers={"User-Agent":"NewLifeFinder/3"}),timeout=20) as response:
                    data=json.load(response)
                for row in data.get("jobs",[]):
                    url=row.get("absolute_url","")
                    if not url.startswith("https://") or url in seen: continue
                    seen.add(url)
                    j={"title":row.get("title",""),"company":board,"location":row.get("location",{}).get("name",""),"description":html.unescape(re.sub(r"<[^>]+>"," ",html.unescape(row.get("content") or "")))[:16000],"pay":"","url":url}
                    j.update(rank_listing(j))
                    jobs.append(j)
            except Exception as e: errors.append(board+": "+str(e))
        if jobs or not errors:
            _snapshot.update(jobs=sorted(jobs,key=lambda j:j["score"],reverse=True),errors=errors,updated=datetime.now(timezone.utc).isoformat())
        else:
            _snapshot.update(errors=errors)
    finally: _lock.release()

def scout_loop():
    while True:
        refresh_jobs()
        time.sleep(900 if _snapshot["errors"] and not _snapshot["jobs"] else 21600)

@app.on_event("startup")
def start_scout():
    threading.Thread(target=scout_loop,daemon=True).start()

@app.get("/api/opportunities")
def opportunities():
    return dict(_snapshot)
+(total-1000).toFixed(2))}function letter(){const j=job();el('draft').value=['Dear Hiring Team,','','I am applying for the '+j.title+' position at '+j.company+(j.location?' in '+j.location:'')+'.',el('summary').value,'','I am interested in relocation, employer-provided housing and paid training where available. Thank you for your consideration.','','Sincerely,',el('name').value].join('\\n')}
async function copyLetter(){try{await navigator.clipboard.writeText(el('draft').value)}catch(e){el('draft').select();document.execCommand('copy')}}
function records(){try{return JSON.parse(localStorage.getItem('newlife.jobs')||'[]')}catch(e){return []}}
function saveJob(){const j=job();if(!j.title||!j.company){alert('Enter title and employer');return}const a=records(),key=(j.title+'|'+j.company+'|'+j.location).toLowerCase();const i=a.findIndex(x=>x.key===key);const row={...j,key,status:el('status').value,date:new Date().toISOString()};if(i<0)a.push(row);else a[i]=row;localStorage.setItem('newlife.jobs',JSON.stringify(a));render()}
function render(){el('tracked').replaceChildren();for(const j of records()){const b=document.createElement('button');b.textContent=j.title+' — '+j.company+' | '+j.status;b.onclick=()=>{for(const k of ['title','company','location','pay','url','description','status'])el(k).value=j[k]||'';window.scrollTo(0,0)};el('tracked').append(b)}}
async function loadOpportunities(){const box=el('opportunities');try{const r=await fetch('/api/opportunities');const data=await r.json();box.replaceChildren();const info=document.createElement('p');info.textContent='Last scan: '+(data.updated||'starting')+' | '+data.jobs.length+' listings | '+data.errors.length+' source errors';box.append(info);for(const j of data.jobs.slice(0,50)){const b=document.createElement('button');b.textContent=j.score+' / 100 | '+j.title+' — '+j.location+(j.housing_signal?' | housing mentioned':'');b.onclick=()=>{for(const k of ['title','company','location','pay','url','description'])el(k).value=j[k]||'';el('title').scrollIntoView()};box.append(b)}}catch(e){box.textContent='Feed unavailable'}}loadOpportunities();
function exportJobs(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(records(),null,2)],{type:'application/json'}));a.download='new-life-jobs.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}render();
</script></body></html>"""

import os, json, threading, time, re, html
from urllib.request import urlopen, Request
from datetime import datetime, timezone

# Public employer ATS feeds; configurable without code changes.
BOARDS = os.getenv("GREENHOUSE_BOARDS", "alterramountaincompany,under-canvas,aramark,delawarenorth,xanterra,pursuitcollection").split(",")
_snapshot = {"jobs": [], "errors": [], "updated": None}
_lock = threading.Lock()

def rank_listing(j):
    t = (j["title"]+" "+j["description"]).lower()
    housing = 30 if re.search(r"employee housing|staff housing|housing provided|housing available|on.site housing",t) and not re.search(r"housing (?:is )?not (?:available|provided)|no employee housing",t) else 0
    fit = 25 if re.search(r"maintenance|painter|painting|facilities|grounds|construction",t) else 12
    earnings = 10 if re.search(r"\$\s*\d+",t) else 0
    speed = 15 if re.search(r"immediate|start immediately|urgent",t) else 5
    stability = 10 if re.search(r"year.round|permanent",t) else 3
    return {"score":housing+fit+earnings+speed+stability,"housing_signal":bool(housing),"arrival_cost":"unverified","breakdown":{"housing":housing,"fit":fit,"earnings":earnings,"speed":speed,"stability":stability}}

def refresh_jobs():
    if not _lock.acquire(blocking=False): return
    try:
        jobs, errors, seen = [], [], set()
        for board in BOARDS:
            board=board.strip()
            if not re.fullmatch(r"[a-zA-Z0-9_-]+",board): continue
            try:
                endpoint="https://boards-api.greenhouse.io/v1/boards/"+board+"/jobs?content=true"
                with urlopen(Request(endpoint,headers={"User-Agent":"NewLifeFinder/3"}),timeout=20) as response:
                    data=json.load(response)
                for row in data.get("jobs",[]):
                    url=row.get("absolute_url","")
                    if not url.startswith("https://") or url in seen: continue
                    seen.add(url)
                    j={"title":row.get("title",""),"company":board,"location":row.get("location",{}).get("name",""),"description":html.unescape(re.sub(r"<[^>]+>"," ",html.unescape(row.get("content") or "")))[:16000],"pay":"","url":url}
                    j.update(rank_listing(j))
                    jobs.append(j)
            except Exception as e: errors.append(board+": "+str(e))
        if jobs or not errors:
            _snapshot.update(jobs=sorted(jobs,key=lambda j:j["score"],reverse=True),errors=errors,updated=datetime.now(timezone.utc).isoformat())
        else:
            _snapshot.update(errors=errors)
    finally: _lock.release()

def scout_loop():
    while True:
        refresh_jobs()
        time.sleep(900 if _snapshot["errors"] and not _snapshot["jobs"] else 21600)

@app.on_event("startup")
def start_scout():
    threading.Thread(target=scout_loop,daemon=True).start()

@app.get("/api/opportunities")
def opportunities():
    return dict(_snapshot)

# Optional public JSON feeds from regional scouts. Only job listing data is accepted.
SCOUT_FEEDS = os.getenv("SCOUT_FEEDS","https://autonomous-company-production-e8363eeb.up.railway.app/api/new-life/opportunities?limit=200").split(",")
REGIONS = {
"Midwest/Great Lakes":"IL IN IA KS MI MN MO NE ND OH SD WI",
"Texas/Gulf":"TX LA MS AL",
"Southeast/Florida":"FL GA SC NC TN KY AR",
"Northeast/Mid-Atlantic":"ME NH VT MA RI CT NY NJ PA DE MD DC VA WV",
"Rockies/Southwest":"CO UT WY MT ID AZ NM NV OK",
"Pacific/Northwest":"CA OR WA",
"Alaska/Hawaii":"AK HI"}
def region_for(location):
    match=re.search(r",\s*([A-Z]{2})(?:\b|$)",location)
    if match:
        for region, states in REGIONS.items():
            if match.group(1) in states.split(): return region
    return "Unclassified"

def scout_rows(errors):
    for endpoint in SCOUT_FEEDS:
        endpoint=endpoint.strip()
        if not endpoint.startswith("https://"): continue
        try:
            with urlopen(Request(endpoint,headers={"User-Agent":"NewLifeFinder/3"}),timeout=20) as response:
                payload=json.loads(response.read(5000000))
            rows=payload if isinstance(payload,list) else payload.get("jobs",payload.get("opportunities",[]))
            for row in rows:
                if not isinstance(row,dict): continue
                j={k:str(row.get(k) or "")[:16000] for k in ("title","company","location","description","pay","url")}
                if row.get("status") in ("rejected","expired","closed","dismissed"): continue
                if row.get("housing"): j["description"] += " Employee housing listed by upstream scout; verify with employer."
                if row.get("salary_min"): j["pay"] = str(row["salary_min"])+" "+str(row.get("salary_period",""))
                if j["title"] and j["url"].startswith("https://"): yield j
        except Exception as e: errors.append("Regional feed: "+type(e).__name__)

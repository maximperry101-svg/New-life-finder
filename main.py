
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
<section><h2>1. Find and evaluate</h2><a href="https://www.coolworks.com/jobs-with-housing" target="_blank" rel="noopener">Browse jobs with housing</a><p>Paste a listing below.</p>
<input id="title" placeholder="Job title"><input id="company" placeholder="Employer"><input id="location" placeholder="Location"><input id="pay" placeholder="Pay"><input id="url" placeholder="Employer application URL"><textarea id="description" placeholder="Job description and housing details"></textarea><button onclick="evaluateJob()">Evaluate job</button><pre id="result"></pre></section>
<section><h2>2. Prepare application</h2><input id="name" placeholder="Your name"><textarea id="summary" placeholder="Your experience and qualifications"></textarea><button onclick="letter()">Generate cover letter</button><textarea id="draft" placeholder="Cover letter"></textarea><button onclick="copyLetter()">Copy letter</button></section>
<section><h2>3. Track applications</h2><select id="status"><option>Saved</option><option>Applied</option><option>Interview</option><option>Rejected</option><option>Offer</option></select><button onclick="saveJob()">Save / update job</button><div id="tracked"></div><button onclick="exportJobs()">Export backup</button><p>Records stay in this browser. No automatic submissions.</p></section>
<script>
const el=id=>document.getElementById(id);const job=()=>Object.fromEntries(['title','company','location','pay','url','description'].map(k=>[k,el(k).value]));
async function evaluateJob(){try{const r=await fetch('/score',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(job())});if(!r.ok)throw Error('Score unavailable');const x=await r.json();el('result').textContent=x.verdict+' | '+x.score+' points\\n'+x.reasons.join('\\n')}catch(e){el('result').textContent=e.message}}
function letter(){const j=job();el('draft').value=['Dear Hiring Team,','','I am applying for the '+j.title+' position at '+j.company+(j.location?' in '+j.location:'')+'.',el('summary').value,'','I am interested in relocation, employer-provided housing and paid training where available. Thank you for your consideration.','','Sincerely,',el('name').value].join('\\n')}
async function copyLetter(){try{await navigator.clipboard.writeText(el('draft').value)}catch(e){el('draft').select();document.execCommand('copy')}}
function records(){try{return JSON.parse(localStorage.getItem('newlife.jobs')||'[]')}catch(e){return []}}
function saveJob(){const j=job();if(!j.title||!j.company){alert('Enter title and employer');return}const a=records(),key=(j.title+'|'+j.company+'|'+j.location).toLowerCase();const i=a.findIndex(x=>x.key===key);const row={...j,key,status:el('status').value,date:new Date().toISOString()};if(i<0)a.push(row);else a[i]=row;localStorage.setItem('newlife.jobs',JSON.stringify(a));render()}
function render(){el('tracked').replaceChildren();for(const j of records()){const b=document.createElement('button');b.textContent=j.title+' — '+j.company+' | '+j.status;b.onclick=()=>{for(const k of ['title','company','location','pay','url','description','status'])el(k).value=j[k]||'';window.scrollTo(0,0)};el('tracked').append(b)}}
function exportJobs(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(records(),null,2)],{type:'application/json'}));a.download='new-life-jobs.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}render();
</script></body></html>"""

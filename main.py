"""The mobile front door. Only public vacancy data is cached here."""
import asyncio
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from threading import Lock
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from verification import check_postings, identity
from match import combine, normalize, gate, NAMES, safe_url, LOCAL
import local_staffing

BASE = Path(__file__).parent
COMPANY = "https://autonomous-company-production-e8363eeb.up.railway.app/api/new-life"
DIRECT = "https://raw.githubusercontent.com/maximperry101-svg/New-life-finder/regional-feed/openings.json"
COOKIE = "__Host-newlife"
ROUTES = {("POST","login"),("GET","workspace"),("GET","profile"),("PUT","profile"),
          ("POST","engine"),("POST","decision"),("POST","packet"),("POST","answer")}
EMPLOYERS={"olympusproperty":"Olympus Property","comstock":"Comstock","wms":"Waypoint Management Services",
           "ackermanngroup":"Ackermann Group","berkshiregroupllc":"Berkshire Group",
           "weinsteinproperties":"Weinstein Properties","paragonpropertiesco":"Paragon Properties"}
BOARDS = [s.strip() for s in os.getenv("GREENHOUSE_BOARDS",",".join(EMPLOYERS)).split(",") if re.fullmatch(r"[a-zA-Z0-9_-]+",s.strip())]
EXTRAS = [s.strip() for s in os.getenv("SCOUT_FEEDS","").split(",") if safe_url(s.strip()) and "autonomous-company-" not in s]
state = {"regional":None, "remote":[], "sources":[], "extras":{}, "errors":[], "extra_errors":[],
         "postings":{}, "filler_checked":None,"synced_at":None,"engine":"starting","via":"starting","last_attempt":None}


def now():
    return datetime.now(timezone.utc)


def age(s):
    try:return (now()-datetime.fromisoformat(s.replace("Z","+00:00"))).total_seconds()
    except (AttributeError,TypeError,ValueError):return float("inf")


async def fetch(url):
    async with httpx.AsyncClient(timeout=14,headers={"User-Agent":"NewLifeFinder/4"}) as c:
        async with c.stream("GET",url) as r:
            r.raise_for_status()
            buf=bytearray()
            async for block in r.aiter_bytes():
                buf+=block
                if len(buf)>8_000_000:raise ValueError("oversize")
            return json.loads(buf)


def validate(data):
    if not isinstance(data,dict) or data.get("version")!=1 or not isinstance(data.get("jobs"),list) or len(data["jobs"])>120:
        raise ValueError("Invalid scout data")
    if not isinstance(data.get("regions"),list) or not set(data["regions"])<=set(NAMES):
        raise ValueError("Missing coverage")
    if not -600<=age(data.get("as_of"))<float("inf"):raise ValueError("Invalid search timestamp")
    if any(not isinstance(r,dict) or not all(k in r for k in ("url","title","employer","state","region","checked")) for r in data["jobs"]):
        raise ValueError("Bad regional row")
    return data


async def refresh():
    errors=[]
    via="company"
    report=None
    try:
        bundle=await fetch(COMPANY+"/board")
        if bundle.get("version")!=2:raise ValueError("Wrong company format")
        state.update({k:bundle[k] for k in ("remote","sources","synced_at","filler_checked","engine")})
        report=validate(bundle["regional"])
    except Exception:
        errors.append("Company feed not available")
    if state["engine"]!="paused" and (not report or age(state["synced_at"])>1800 or age(report["as_of"])>18000):
        try:
            direct=validate(await fetch(DIRECT))
            if not report or age(direct["as_of"])<=age(report["as_of"]):
                report=direct
                via="scout fallback"
        except Exception:
            errors.append("Direct scout unavailable")
    if report and (not state["regional"] or age(report["as_of"])<=age(state["regional"]["as_of"])):
        state.update(regional=report,via=via)
    elif state["regional"]:
        errors.append("Showing the last good report")
    state.update(errors=errors,last_attempt=now().isoformat())


async def refresh_extras():
    if state["engine"]=="paused":return
    failures=[]
    async def pull(label,url,ats):
        try:
            data=await fetch(url)
            rows=data if isinstance(data,list) else data.get("jobs",data.get("opportunities"))
            if not isinstance(rows,list): raise ValueError()
            if ats:
                rows=[dict(title=r.get("title"),company=EMPLOYERS.get(label,label),location=(r.get("location") or {}).get("name"),
                    url=r.get("absolute_url"),content=r.get("content"),checked=datetime.now(LOCAL).date().isoformat(),state="listed")
                    for r in rows if isinstance(r,dict)]
            state["extras"][EMPLOYERS.get(label,label)]=rows[:1500]
        except Exception:
            failures.append(label+" unavailable")
            state["extras"].pop(EMPLOYERS.get(label,label),None)
    async def pull_local():
        # Independent from the national scouts and housing requirement.
        results=await asyncio.gather(*(fetch(local_staffing.query_url(area)) for area in local_staffing.AREAS),return_exceptions=True)
        valid=[rows for rows in results if isinstance(rows,list)]
        if not valid:
            failures.append(local_staffing.SOURCE+" unavailable")
            state["extras"].pop(local_staffing.SOURCE,None)
            return
        if len(valid)!=len(results):failures.append(local_staffing.SOURCE+" partial search")
        today=datetime.now(LOCAL).date()
        listings={row['url']:row for batch in valid for row in local_staffing.records(batch,today)}
        state["extras"][local_staffing.SOURCE]=list(listings.values())
    await asyncio.gather(*(pull(s,"https://boards-api.greenhouse.io/v1/boards/"+s+"/jobs?content=true",True) for s in BOARDS),
                         *(pull(urlsplit(s).hostname,s,False) for s in EXTRAS),pull_local())
    state["extra_errors"]=failures


async def verify():
    if not state["regional"]:
        for _ in range(30):
            await asyncio.sleep(1)
            if state["regional"]:break
    await check_postings(state)


async def loop(fn,period):
    while True:
        try:await fn()
        except Exception as exc:logging.error("New Life refresh %s",type(exc).__name__)
        await asyncio.sleep(period if state["regional"] or fn==refresh_extras else 30)


@asynccontextmanager
async def lifespan(app):
    tasks=[asyncio.create_task(loop(refresh,180)),asyncio.create_task(loop(refresh_extras,21600)),asyncio.create_task(loop(verify,600))]
    yield
    for t in tasks:t.cancel()
    await asyncio.gather(*tasks,return_exceptions=True)


app=FastAPI(title="New Life",lifespan=lifespan,docs_url=None,redoc_url=None)


@app.middleware("http")
async def privacy(request,call_next):
    response=await call_next(request)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
        "Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'; img-src 'self' data:"})
    return response


@app.get("/",response_class=HTMLResponse)
@app.get("/new-life",response_class=HTMLResponse)
def home():
    return (BASE/"index.html").read_text()


@app.get("/board.js")
def script():return Response((BASE/"board.js").read_text(),media_type="application/javascript")


@app.get("/board.css")
def style():return Response((BASE/"board.css").read_text(),media_type="text/css")


@app.get("/health")
def health():
    return {"ok":True,"version":4,"ai_calls":0,"scout":bool(state["regional"]),
            "company":state["via"]=="company","filler":age(state["filler_checked"])<3600}


_cache_lock=Lock()
_last_batch=None
_last_ranking=None


def ranked(streams):
    # Feed refreshes replace entire lists. A different list or a new local
    # calendar date invalidates the cache immediately. Never cache private data.
    global _last_batch,_last_ranking
    today=datetime.now(LOCAL).date()
    with _cache_lock:
        if (_last_batch and _last_batch[0]==today and len(_last_batch[1])==len(streams)
            and all(k==old_key and rows is old_rows for (k,rows),(old_key,old_rows) in zip(streams,_last_batch[1]))):
            return _last_ranking
        _last_ranking=combine(streams,today)
        _last_batch=(today,streams)
        return _last_ranking


@app.get("/api/opportunities")
def opportunities():
    s={**state,"extras":dict(state["extras"])}
    feed=s["regional"] or {}
    coverage=[NAMES[k] for k in dict.fromkeys(feed.get("regions",[])) if k in NAMES]
    streams=[("scout",feed.get("jobs",[])),*s["extras"].items(),("remote",s["remote"])]
    rows,rejected,duplicates=ranked(streams)
    jobs=[dict(j) for j in rows]
    stale=age(feed.get("as_of"))>5*3600
    errors=s["errors"]+s["extra_errors"]
    for src in s["sources"]:
        if src.get("last_result")=="error":errors.append(str(src["source"])+" sync failed")
    if stale and feed:errors.append("Scout report is over 5 hours old")
    if feed and len(coverage)<7:errors.append("Partial regional coverage")
    checked=0
    entries={j["id"]:j for j in feed.get("jobs",[]) if isinstance(j.get("id"),str)}
    for j in jobs:
        j["recheck_required"]=s["engine"]=="paused" or "Recheck posting" in j.get("missing",[])
        if j["recheck_required"]:
            j.update(local_cash=False,soon=False)
        if j["origin"]!="scout":continue
        entry=entries.get(j["id"]) if isinstance(j.get("id"),str) else None
        result=s["postings"].get(identity(entry)) if entry else None
        found=False
        recheck=False
        if result and (now()-result[0]).total_seconds()<=5*3600:
            found=result[1]=="posting found"
            recheck=result[1]=="recheck"
            if found:
                checked+=1
                j["posting_seen"]=result[0].isoformat()
            if recheck:
                j["missing"]=["Recheck employer link",*j.get("missing",[])]
        if recheck or (stale and not found):
            j.update(recheck_required=True,local_cash=False,soon=False)
        if j["recheck_required"] and j["group"]=="matches":
            j.update(group="check",tier="Recheck")
    regions={k:sum(j["region"]==k and not j["remote"] for j in jobs) for k in NAMES.values()}
    return {"jobs":jobs,"postings_found":checked,"regions":regions,"coverage":coverage,"stale":stale,"updated":feed.get("as_of"),
        "sources":s["sources"],"synced_at":s["synced_at"],"checked":s["last_attempt"],"via":s["via"],
        "filler_checked":s["filler_checked"],"engine":s["engine"],"errors":errors,"rejected":rejected,
        "duplicates":duplicates,"employer_feeds":{k:len(v) for k,v in s["extras"].items()}, "regional_received":len(feed.get("jobs",[])),"remote_received":len(s["remote"])}


class Job(BaseModel):
    title:str=Field(min_length=1,max_length=300)
    company:str=Field(default="",max_length=300)
    location:str=Field(default="",max_length=300)
    description:str=Field(default="",max_length=16000)
    pay:str=Field(default="",max_length=120)
    housing:str=Field(default="",max_length=1000)
    url:str=Field(default="",max_length=2048)


@app.post("/score")
def score(job:Job):
    row=job.model_dump()
    row["checked"]=datetime.now(LOCAL).date().isoformat()
    item=normalize(row,"manual")
    if not item:return {"score":0,"verdict":"REJECT","reasons":gate(row) or ["Check the employer link and describe a housing option for out-of-town work."]}
    return {"score":item["score"],"verdict":item["tier"],"job":item,"reasons":item["missing"]}


async def forward(method,path,session,body):
    headers={"Authorization":"Bearer "+session} if session else {}
    async with httpx.AsyncClient(timeout=26,follow_redirects=False) as c:
        return await c.request(method,COMPANY+path,headers=headers,json=body)


@app.api_route("/api/owner/{name}",methods=["GET","PUT","POST"])
async def proxy(name:str,request:Request):
    if request.headers.get("X-New-Life")!="board" or request.headers.get("sec-fetch-site","same-origin") not in ("same-origin","none"):
        raise HTTPException(403,"Open New Life directly.")
    if name=="logout" and request.method=="POST":
        r=JSONResponse({"ok":True})
        r.delete_cookie(COOKIE,secure=True,httponly=True,samesite="strict")
        return r
    if (request.method,name) not in ROUTES:raise HTTPException(404)
    session=request.cookies.get(COOKIE,"")
    if name!="login" and not re.fullmatch(r"[0-9]+\.[a-f0-9]{64}",session):
        raise HTTPException(401,"Sign in first.")
    body=None
    if request.method!="GET":
        if len(await request.body())>85000:raise HTTPException(413,"Request too large.")
        try:body=await request.json()
        except ValueError:raise HTTPException(422,"Invalid request.")
    try:
        resp=await forward(request.method,"/login" if name=="login" else "/owner/"+name,session if name!="login" else "",body)
        data=resp.json()
    except (httpx.HTTPError,ValueError):
        raise HTTPException(503,"Company unavailable. Try again shortly.")
    if resp.status_code!=200:
        message=data.get("detail") if isinstance(data,dict) else None
        raise HTTPException(resp.status_code if 400<=resp.status_code<=599 else 502,
                            message if isinstance(message,str) else "Check your entry and try again.")
    if name=="login":
        if not re.fullmatch(r"[0-9]+\.[a-f0-9]{64}",data.get("session","")):raise HTTPException(502)
        r=JSONResponse({"ok":True})
        r.set_cookie(COOKIE,data["session"],secure=True,httponly=True,samesite="strict",max_age=30*86400)
        return r
    return data

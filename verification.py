"""Read-only checks of individual, public employer postings on two fixed sites."""
import asyncio
import html
import re
from datetime import datetime, timezone

import httpx

ARAMARK="https://careers.aramark.com/job/"
VAIL="https://jobs.vailresortscareers.com/"
STOP=re.compile(r"no longer (?:available|accepting applications|open)|(?:job|position|requisition) (?:has been|is) (?:filled|closed|expired)|posting has expired|job you are looking for is no longer",re.I)
ROLLING=re.compile(r"\b(?:until|before|if|once) (?:the |this )?(?:position|job|requisition) (?:has been|is) (?:filled|closed)\b",re.I)


def target(url):
    if not isinstance(url,str):return None
    if re.fullmatch(re.escape(ARAMARK)+r"[a-zA-Z0-9-]+/[a-zA-Z0-9-]+/[0-9]{5,10}/?",url):return ARAMARK
    if re.fullmatch(re.escape(VAIL)+r"[a-zA-Z0-9-]+/job/[a-zA-Z0-9-]+/[0-9]{8,14}/?",url):return VAIL
    return None


def identity(j):
    return tuple(str(j.get(k)) for k in ("id","url","title","pay","rent","checked"))


def evidence(j,markup):
    site=target(j.get("url"))
    if not site:return "unknown"
    raw=re.sub(r"<(script|style)\b[^>]*>.*?</\1>"," ",markup,flags=re.I|re.S)
    text=" ".join(html.unescape(re.sub(r"<[^>]+>"," ",raw)).lower().split())
    if STOP.search(ROLLING.sub(" ",text)):return "recheck"
    if "apply now" not in text:return "unknown"
    if not all(w in text for w in re.findall(r"[a-z]{3,}",j["title"].lower())):return "unknown"
    if site==ARAMARK:
        if j["url"].strip("/").split("/")[-1] not in text:return "unknown"
        if j.get("rent")!=[0,0,"month"]:return "unknown"
        if not re.search(r"free (?:room (?:&|and) board|(?:private |on.site )?(?:housing|accommodations))",text):return "unknown"
        if not re.search(r"(?:meals|food)",text):return "unknown"
    if site==VAIL:
        req=j.get("id","").split("-")[-1]
        if not re.fullmatch(r"\d{5,8}",req) or req not in text:return "unknown"
        if not re.search(r"housing avail\s*ability\s*:?\s*yes\b",text):return "unknown"
    pay=j.get("pay")
    if not isinstance(pay,list) or len(pay)!=2:return "unknown"
    rates={float(x) for x in re.findall(r"\$\s*(\d{1,3}(?:\.\d{1,2})?)(?![\d.,])",text)}
    if not all(value in rates for value in pay):return "unknown"
    return "posting found"


async def inspect_one(client,j):
    async with client.stream("GET",j["url"]) as r:
        if r.status_code in (404,410):return "recheck"
        if r.status_code in (403,429):return "unavailable"
        if r.status_code!=200 or "text/html" not in r.headers.get("content-type",""):return "unknown"
        buf=bytearray()
        async for data in r.aiter_bytes():
            buf+=data
            if len(buf)>2_000_000:return "unknown"
    return evidence(j,buf.decode("utf-8","replace"))


async def check_postings(state):
    if state.get("engine")!="running":return
    rows=(state.get("regional") or {}).get("jobs",[])
    eligible=[j for j in rows if j.get("state")=="listed" and target(j.get("url"))]
    now=datetime.now(timezone.utc)
    keep={identity(j) for j in eligible}
    checks={k:v for k,v in state.get("postings",{}).items() if k in keep}
    state["postings"]=checks
    async def read_site(site):
        n=0
        if any(target(key[1])==site and r=="unavailable" and (now-time).total_seconds()<4*3600
               for key,(time,r) in checks.items()):return
        async with httpx.AsyncClient(timeout=10,follow_redirects=False,headers={"User-Agent":"NewLifeEmploymentScout/1.0"}) as client:
            for job in eligible:
                if target(job.get("url"))!=site:continue
                key=identity(job)
                if key in checks and (now-checks[key][0]).total_seconds()<4*3600:continue
                if n>=8 or state.get("engine")!="running":break
                if n:await asyncio.sleep(1.5)
                try:result=await inspect_one(client,job)
                except (httpx.HTTPError,ValueError,TypeError):result="unknown"
                checks[key]=(now,result)
                n+=1
                if result=="unavailable":break
    await asyncio.gather(read_site(ARAMARK),read_site(VAIL))

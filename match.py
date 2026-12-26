"""One gate and rubric for regional, manual, ATS and remote records."""
from datetime import date, datetime, timedelta, timezone
import html
import ipaddress
import math
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("America/Indiana/Indianapolis")
CODES = ("MW", "TX", "SE", "NE", "RM", "PAC", "AK")
REGIONS = {
"Midwest/Great Lakes":"IL IN IA KS MI MN MO NE ND OH SD WI",
"Texas/Gulf":"TX LA MS AL",
"Southeast/Florida":"FL GA SC NC TN KY AR",
"Northeast/Mid-Atlantic":"ME NH VT MA RI CT NY NJ PA DE MD DC VA WV",
"Rockies/Southwest":"CO UT WY MT ID AZ NM NV OK",
"Pacific/Northwest":"CA OR WA",
"Alaska/Hawaii":"AK HI"}
BLOCKED_TITLE = ["vice president","director","counsel","attorney","product manager",
 "account executive","account manager","sales","software","data engineer","principal",
 "staff engineer","senior","chief","underwriter","marketing","customer success",
 "business development","clinical","academic advisor","accounting","territory manager",
 "developer","legal","recruiter","human resources","forecasting","pricing"]
ENGINEER_OK = ["maintenance engineer","building engineer","facilities engineer"]
TRADE_TERMS = ["painter","painting","maintenance","facilities","warehouse","manufacturing",
 "production","assembler","deckhand","ranch","custodian","janitor","grounds","lodge",
 "resort","hotel","housekeeping","groundskeeper","laborer","construction","renovation",
 "drywall","framing","flooring","forklift","material handler","seasonal","crew",
 "handyman","apartment","make ready","turn technician","hospitality","kitchen",
 "dishwasher","laundry","caretaker","property"]
BLOCKED_REQUIREMENTS = ["cdl","commercial driver","licensed electrician","journeyman",
 "master electrician","hvac certification","epa certification","bachelor","degree required",
 "pe license","registered nurse","cpa","bar admission"]
HOUSING_TERMS = ["employee housing","housing provided","housing available","staff housing",
 "dorm","bunkhouse","room and board","live on site","live-on-site","on-site housing",
 "lodging provided","housing listed by upstream scout"]
LOCAL_TERMS = ["indianapolis","carmel","fishers","greenwood","lawrence","beech grove",
 "speedway","plainfield","avon","brownsburg","noblesville","cicero"]
NAMES=dict(zip(CODES,REGIONS))
TRANSFER=("guest services","front desk","attendant","estimator","estimating","takeoff","apprentice","trainee",
          "coordinator","operations associate","customer support","customer service","dispatcher","hat maker",
          "logistics","inspection","production","shipping","installer","fabricat","technician","housekeeper",
          "equipment operator","route helper","steward","camp host","grounds","dockhand","driver helper")
HOUSING_TERMS+=["company housing","employee lodging","housing included","provides housing","free housing",
                "on site housing","housing is available","staff accommodations","subsidized housing","staff apartments"]
WEAK_HOUSING=re.compile(r"no (?:employee |staff |on.site )?(?:housing|lodging)|(?:housing|lodging) (?:is )?(?:not |un)(?:available|provided|included)|(?:repair|maintain|clean|maintenance)(?:ing|s| of)? (?:the )?(?:employee|staff) housing|does not (?:provide|offer) housing|(?:housing|lodging) (?:is )?unconfirmed|housing allowance only|not eligible for (?:employee |staff )?housing", re.I)
BLOCKED_HOSTS=("indeed.com","ziprecruiter.com","simplyhired.com","glassdoor.com","linkedin.com","monster.com")
LOWERED=lambda s:str(s or "").strip().lower()


def safe_url(link):
    try:
        parts=urlsplit(str(link or "").strip())
        host=parts.hostname or ""
        if (parts.scheme!="https" or "." not in host or parts.port not in (None,443) or
            parts.username is not None or not re.fullmatch(r"[a-z0-9.-]+",host)
            or host.endswith((".local",".internal",".localhost")) or any(host==d or host.endswith("."+d) for d in BLOCKED_HOSTS)):
            return ""
        try:
            ipaddress.ip_address(host)
            return ""
        except ValueError: pass
        pairs=[(k,v) for k,v in parse_qsl(parts.query,keep_blank_values=True)
               if not k.lower().startswith("utm_") and k.lower() not in ("gclid","fbclid")]
        if any(k.lower() in ("token","auth","session","key","signature","email") for k,v in pairs): return ""
        return urlunsplit(("https",host,parts.path,urlencode(pairs),parts.fragment))
    except (TypeError, ValueError): return ""


def region_for(location):
    for code in re.findall(r"(?:^|,\s*|\s)([A-Z]{2})(?=$|,|\s|\))",location or ""):
        for name,states in REGIONS.items():
            if code in states.split():return name
    return "Unclassified"


def finite(n,lo=0,hi=100_000):
    return isinstance(n,(int,float)) and not isinstance(n,bool) and math.isfinite(n) and lo<=n<=hi


def iso(v):
    try:return date.fromisoformat(str(v))
    except ValueError:return None


def num(v):
    return f"${v:,.2f}".rstrip("0").rstrip(".")


def money(pay,period):
    if not isinstance(pay,(list,tuple)) or len(pay)!=2 or not all(finite(n,0.01,1_000_000) for n in pay) or pay[0]>pay[1]:
        return ""
    return num(pay[0])+("–"+num(pay[1]) if pay[1]!=pay[0] else "")+"/"+period


def gate(j):
    title=LOWERED(j["title"])
    desc=LOWERED(j.get("description"))
    text=title+" "+desc
    location=LOWERED(j.get("location"))
    stop=[]
    if not title:stop.append("Missing title")
    if re.search(r"\b(canada|canadian resident|mexico|united kingdom|australia)\b",location) and not j.get("remote"):
        stop.append("Outside US")
    if any(re.search(r"\b"+re.escape(term)+r"\b",title) for term in BLOCKED_TITLE) or (
        "engineer" in title and not any(t in title for t in ENGINEER_OK)):
        stop.append("Specialist or unrelated title")
    if re.search(r"commission[ -]only|unpaid (?:work|training|internship)|pay (?:an? )?(?:application|employment) fee|crypto|forex",text):
        stop.append("Unpaid, fee or unrelated role")
    if not any(x in title for x in TRADE_TERMS+list(TRANSFER)) and not (
        j.get("training") or re.search(r"paid training|will train|no experience (?:required|necessary)",desc)):
        stop.append("No matching role or training")
    for line in re.split(r"[.\n;!]",text):
        if re.search(r"not required|preferred|optional|will train|or equivalent (?:work )?experience|no cdl|non.cdl",line): continue
        if any(re.search(r"\b"+re.escape(x)+r"\b",line) for x in BLOCKED_REQUIREMENTS) and (
            re.search(r"must|required|mandatory|minimum|need(?:s|ed)? |requires|valid cdl",line)
            or line.startswith(title) and any(x in title for x in BLOCKED_REQUIREMENTS)):
            stop.append("Mandatory credential"); break
    if j.get("url") and not safe_url(j["url"]):stop.append("Use a direct employer link")
    if j.get("remote") and not re.search(r"\b(?:us|usa|united states|north america|worldwide|anywhere|global)\b",location):
        stop.append("US eligibility unclear")
    return stop


def rank(j,today):
    desc=LOWERED(j["description"])
    title=LOWERED(j["title"])
    htext=LOWERED(j.get("housing"))
    housing=bool(htext and htext not in {"none","no","false","unknown","0","n/a","not provided","not available"}) or any(k in desc for k in HOUSING_TERMS)
    if WEAK_HOUSING.search(desc+" "+htext) or j.get("remote"): housing=False
    j["housing_signal"]=housing
    rent=j.get("rent")
    rent_pm=None
    if housing and isinstance(rent,list) and len(rent)==3 and all(finite(v) for v in rent[:2]) and rent[0]<=rent[1]:
        mult={"day":365/12,"week":52/12,"fortnight":26/12,"month":1}.get(str(rent[2]))
        if mult:rent_pm=round(rent[1]*mult,2)
    j["monthly_rent"]=rent_pm
    state=j["state"]
    checked=iso(j.get("checked"))
    outdated=not checked or checked>today or (today-checked).days>7
    start=iso(j.get("start"))
    later=bool(start and (start-today).days>30)
    fast=j.get("start")=="ASAP" or bool(start and 0<=(start-today).days<=14) or bool(re.search(r"immediate start|start immediately",desc))
    local=bool(re.search(r",\s*(?:IN|Indiana)\b",j["location"],re.I)) and LOWERED(j["location"]).split(",")[0].strip() in LOCAL_TERMS
    trade=bool(re.search(r"maintenan|painting|painter|facilit|grounds|construction|drywall|handyman|estimat|takeoff|building engineer|coating",title))
    train=j.get("training") or bool(re.search(r"paid training|apprentice|will train|training provided",desc))
    wage=j.get("hourly")
    flags=[]
    if state!="listed" or outdated:flags.append("Recheck posting")
    if not j.get("pay"):flags.append("Pay")
    if not j.get("remote") and not local:
        flags.append("Day-one room" if housing else "Housing benefit unconfirmed")
        if rent_pm is None:flags.append("Rent")
        if not finite(j.get("fees")):flags.append("Move-in costs")
    if j.get("specialty"):flags.append("Technical experience")
    if not fast and not start:flags.append("Start date")
    flags+=["Guaranteed hours","First payday"]
    rating={
        "housing": (14 if housing else 0)+(0 if rent_pm is None else 12 if rent_pm<=450 else 9 if rent_pm<=750 else 5 if rent_pm<=1000 else 2)
                 +(2 if housing and j.get("payroll_rent") else 0)+(2 if housing and j.get("fees")==0 else 0),
        "fit":(25 if trade else 19 if train else 16)-(6 if j.get("specialty") else 0),
        "career":min(20,(0 if not wage else 16 if wage>=23 else 14 if wage>=20 else 12 if wage>=17 else 8)+
                   (4 if train else 2 if j.get("permanent") else 0)),
        "speed":0 if later else 12 if fast else 7 if start and start>=today else 0,
        "stability":(6 if j.get("permanent") else 0)+(4 if j.get("full_time") else 0)
    }
    # Low rent alone overstates affordability at low wages. Compare posted
    # housing to a 35-hour gross scenario, not a guarantee of hours or take-home.
    if wage and rent_pm is not None:
        remaining=wage*35*52/12-rent_pm-(j.get("parking") if finite(j.get("parking")) else 0)
        if remaining<2000:rating["housing"]=max(0,rating["housing"]-7)
        elif remaining>=2400:rating["housing"]=min(30,rating["housing"]+3)
    if finite(j.get("fees")) and j["fees"]>0:
        rating["housing"]=max(0,rating["housing"]-3)
    score=sum(rating.values())
    group="matches"
    if j.get("remote"):group="remote"
    elif local:group="local"
    elif later:group="later"
    elif outdated or state!="listed" or not housing or not j.get("pay") or not j.get("url"):group="check"
    if group=="check":score=min(score,64)
    if group=="later":score=min(score,64)
    if group=="matches" and score<65:group="check"
    if group=="matches" and rent_pm is None:
        score=min(74,score)
    if group=="matches" and j.get("specialty"):score=min(74,score)
    if group=="matches" and j.get("fees") is None:score=min(84,score)
    j.update(score=score,breakdown=rating,group=group,missing=flags,arrival_cost="unverified",
             tier="Priority review" if score>=85 else "Prepare" if score>=75 else "Investigate" if score>=65 else "Research")
    return j


def normalize(row,origin="scout",today=None):
    today=today or datetime.now(LOCAL).date()
    state=LOWERED(row.get("state") or row.get("status") or "check")
    if state in {"closed","expired","rejected","withdrawn","filled","dismissed","inactive"}:return None
    if any(iso(row.get(k)) and iso(row[k])<today for k in ("deadline","end")):return None
    title=str(row.get("title") or "").strip()[:300]
    company=str(row.get("employer") or row.get("company") or "").strip()[:300]
    location=str(row.get("location") or "").strip()[:300]
    url=safe_url(row.get("url"))
    if origin!="manual" and (not title or not company or not url):return None
    if row.get("url") and not url:return None
    remote=(origin=="remote" or row.get("remote") is True)
    housing=row.get("housing") or ""
    if not isinstance(housing,str):housing="Housing flagged by source. Confirm terms." if housing else ""
    description=" ".join(str(row.get(k) or "") for k in ("description","terms","requirements","employment_type") if row.get(k))[:5000]
    if not description and row.get("content"):description=html.unescape(re.sub(r"<[^>]*>"," ",html.unescape(str(row["content"]))))[:5000]
    period="hr"
    pay=row.get("pay")
    if not pay and (row.get("salary_min") or row.get("salary_max")):
        lo,hi=row.get("salary_min"),row.get("salary_max")
        period={"hour":"hr","hourly":"hr","year":"yr","month":"mo","week":"wk"}.get(row.get("salary_period"),"period unknown")
        pay=[lo or hi,hi or lo] if lo else ("Up to "+num(hi)+"/"+period if finite(hi) else "")
    wage=None
    if isinstance(pay,list):
        label=money(pay,period)
        if label and period=="hr" and finite(pay[0],1,300):wage=pay[0]
    else:
        label=str(pay or "")[:120]
        m=re.search(r"\$(\d{1,3}(?:\.\d{1,2})?)(?:\s*[-–]\s*\$?[\d.]+)?\s*(?:/|per )\s*(?:hr|hour)\b",label or description,re.I)
        if m and "up to" not in label.lower():
            wage=float(m.group(1));label=label or m.group(0)
    j={k:row.get(k) for k in ("start","end","deadline","terms","requirements","rent","fees","hours","specialty","training","permanent","full_time","parking","payroll_rent")}
    j.update(title=title,company=company,location=location,description=description,url=url,housing=housing[:1000],
             source_url=safe_url(row.get("source")),housing_url=safe_url(row.get("housing_url")),
             source=str(row.get("source") or "Company") if remote else "Regional scout" if origin=="scout" else origin,
             origin=origin,region=NAMES.get(row.get("region"),region_for(location)),remote=remote,
             state=state,checked=row.get("checked") or str(row.get("updated_at") or "")[:10],pay=label,hourly=wage)
    if gate(j):return None
    if origin=="manual" and not j.get("housing") and not any(k in LOWERED(description) for k in HOUSING_TERMS):
        if not any(loc in LOWERED(location) for loc in LOCAL_TERMS):return None
    if not remote and origin not in ("scout","manual") and j["region"]=="Unclassified":return None
    j["key"]="|".join(LOWERED(x) for x in (title,company,location))[:590]
    if row.get("id") and origin=="scout":j["id"]=row["id"]
    return rank(j,today)


def combine(streams,today=None):
    jobs=[];seen=set();rejected=duplicates=0
    for origin,rows in streams:
        for row in rows:
            try:j=normalize(row,origin,today)
            except (AttributeError,ValueError,TypeError,KeyError,IndexError,OverflowError):j=None
            if not j:
                rejected+=1;continue
            if origin not in ("scout","remote") and j["group"]=="check" and not j["housing_signal"]:
                rejected+=1;continue
            # A single employer portal may list several different roles.
            key=re.sub("[^a-z0-9]+","",j["key"])
            u=(j["url"],LOWERED(j["title"]),LOWERED(j["location"]))
            if key in seen or u in seen:
                duplicates+=1; continue
            seen.update([key,u]);jobs.append(j)
    order=["matches","check","later","local","remote"]
    jobs.sort(key=lambda j:(order.index(j["group"]),-j["score"],j["title"]))
    return jobs,rejected,duplicates

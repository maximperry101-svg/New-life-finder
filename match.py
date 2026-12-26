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
 "resort","hotel","housekeeping","groundskeeper","laborer","general labor","construction","renovation",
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
 "speedway","plainfield","avon","brownsburg","noblesville","cicero","westfield",
 "whitestown","zionsville","mccordsville","fortville","sheridan","broad ripple","castleton"]
NAMES=dict(zip(CODES,REGIONS))
TRANSFER=("valet","stocker","merchandiser","dog sledding guide","retail sales worker","retail associate","detailer","host / hostess","barista","busser","porter","guest services","front desk","attendant","estimator","estimating","takeoff","apprentice","trainee",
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


def lodging_mode(row,description):
    mode=LOWERED(row.get("lodging_mode"))
    if mode in ("reimbursed","allowance","unknown"):return mode
    s=LOWERED(row.get("housing"))+" "+LOWERED(description)
    if re.search(r"no (?:company |employer )?(?:paid )?(?:hotel|lodging)|(?:hotel|lodging) (?:is )?not (?:covered|provided|paid)|own lodging|arrange your own",s):
        return "unknown"
    if re.search(r"(?:hotel|lodging).{0,25}reimburs|reimburs.{0,25}(?:hotel|lodging)|pay (?:for )?(?:your )?(?:own )?(?:hotel|lodging) (?:first|upfront)",s):
        return "reimbursed"
    if mode=="paid_hotel" or re.search(r"(?:employer|company)[ -]+(?:books and pays|pays|paid).{0,32}(?:hotel|lodging)|hotel rooms? (?:is |are )?provided",s):
        return "paid_hotel"
    if not row.get("rent") and re.search(r"lodging (?:stipend|allowance)|per diem only|per diem for lodging",s):
        return "allowance"
    return ""


def gate(j):
    title=LOWERED(j["title"])
    desc=LOWERED(j.get("description"))
    text=title+" "+desc
    location=LOWERED(j.get("location"))
    stop=[]
    if not title:stop.append("Missing title")
    if re.search(r"\b(canada|canadian resident|(?<!new )mexico|united kingdom|australia)\b",location) and not j.get("remote"):
        stop.append("Outside US")
    if re.search(r"\b(pharmacy|pharmacist|nurse|physician|clinical|therapist|technical leader|chief|sr\.|epa certified|licensed plumber|certified electrician|internship|future growth|prospect pool)\b",title):
        stop.append("Specialized credentials or no current vacancy")
    if j.get("origin") not in ("manual","scout","remote") and re.search(r"\b(?:sr|supervisor|manager|bilingual|asset management|lead maintenance|leasing|intern|talent pool|regional|certified)\b",title):
        stop.append("Specialized employer role or pipeline")
    if j.get("remote") and not re.search(r"customer (?:service|support)|operations (?:coordinator|associate)|estimat|takeoff|dispatch|project (?:assistant|coordinator)|scheduling|logistics|entry.level|paid trainee|data entry",title):
        stop.append("Remote role outside current experience")
    retail=bool(re.fullmatch(r"(?:retail )?sales (?:stocker|worker|floor associate|clerk)(?:\s*[-–|].*)?",title))
    if any(re.search(r"\b"+re.escape(term)+r"\b",title) for term in BLOCKED_TITLE if not (term=="sales" and retail)) or (
        "engineer" in title and not any(t in title for t in ENGINEER_OK)):
        stop.append("Specialist or unrelated title")
    if re.search(r"commission[ -]only|unpaid (?:work|training|internship)|pay (?:an? )?(?:application|employment) fee|crypto|forex",text):
        stop.append("Unpaid, fee or unrelated role")
    if not any(x in title for x in TRADE_TERMS+list(TRANSFER)) and not (
        j.get("training") or re.search(r"paid training|will train|no experience (?:required|necessary)",desc)):
        stop.append("No matching role or training")
    for line in re.split(r"[.\n;!]",text):
        if re.search(r"not required|preferred|optional|will train|or equivalent (?:work )?experience|no cdl|non.cdl|no (?:hvac|epa) certification required|is a plus|are a plus|willing to train|within \d+ days",line): continue
        if any(re.search(r"\b"+re.escape(x)+r"\b",line) for x in BLOCKED_REQUIREMENTS) and (
            re.search(r"must|required|mandatory|minimum|need(?:s|ed)? |requires|valid cdl",line)
            or line.startswith(title) and any(x in title for x in BLOCKED_REQUIREMENTS)):
            stop.append("Mandatory credential"); break
    if re.search(r"\b(?:must (?:have|hold|possess)|requires?|mandatory) (?:a |an )?(?:valid |current )?(?:epa|cdl|journeyman|hvac certification|bachelor)",text):
        stop.append("Mandatory credential")
    if re.search(r"housing (?:is )?(?:available )?only to (?:staff|employees) (?:who are |aged )?18[-–]28",text):
        stop.append("Housing eligibility restricted")
    if j.get("url") and not safe_url(j["url"]):stop.append("Use a direct employer link")
    if j.get("remote") and not re.search(r"\b(?:us|usa|united states|north america|worldwide|anywhere|global)\b",location):
        stop.append("US eligibility unclear")
    return stop


def pay_timing(j):
    """Recognize only explicit payroll language; never promise first payday."""
    text = LOWERED(j.get("payroll"))
    if not text or re.search(r"\b(?:confirm|ask|unknown|may|might|eligible|eligibility|up to|after first|not|if|check|verify)\b|\?", text):
        return "unknown"
    if re.search(r"\b(?:same[ -]day|daily|next[ -]day) (?:pay|payroll|payment)\b|^(?:daily|same[ -]day|next[ -]day)$", text):
        return "daily"
    if re.search(r"\b(?:bi[ -]?weekly|every (?:two|2) weeks|semi[ -]?monthly|twice a month)\b", text):
        return "other"
    if re.search(r"\b(?:weekly|every week|paid every friday)\b", text):
        return "weekly"
    return "unknown"


def rank(j,today):
    desc=LOWERED(j["description"])
    title=LOWERED(j["title"])
    htext=LOWERED(j.get("housing"))
    housing=bool(htext and htext not in {"none","no","false","unknown","0","n/a","not provided","not available"}) or any(k in desc for k in HOUSING_TERMS)
    mode=j.get("lodging_mode")
    if mode=="paid_hotel":housing=True
    if mode in ("reimbursed","allowance","unknown") or WEAK_HOUSING.search(desc+" "+htext) or j.get("remote"): housing=False
    j["housing_signal"]=housing
    rent=j.get("rent")
    rent_pm=None
    if housing and not mode and isinstance(rent,list) and len(rent)==3 and all(finite(v) for v in rent[:2]) and rent[0]<=rent[1]:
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
    trade=bool(re.search(r"maintenan|painting|painter|facilit|grounds|construction|drywall|handyman|estimat|takeoff|building engineer|coating|\bstocker\b|\bwarehouse (?:worker|associate)\b",title))
    train=j.get("training") or bool(re.search(r"paid training|apprentice|will train|training provided",desc))
    wage=j.get("hourly")
    free_room=rent_pm==0 and housing
    meals=free_room and bool(re.search(r"three meals|free meals|meals (?:provided )?at no (?:charge|cost)|meals daily|lodging and meals at no charge|room and meals at no charge",htext))
    private_room=free_room and "private" in htext
    continuity=free_room and bool(re.search(r"retained|days off|time off",htext))
    hands_on=bool(re.search(r"housekeep|cleaning|custodi|detailer|porter|dishwash|dining room|equipment operator|delivery|production|stock(?:ing|er)|warehouse|merchandis|liner installer|retail sales worker",title))
    flags=[]
    if state!="listed" or outdated:flags.append("Recheck posting")
    if not j.get("pay"):flags.append("Pay")
    if mode:
        flags+=["Who pays at check-in","First night and card hold","Lodging between projects","Travel and mileage pay"]
    elif not j.get("remote") and not local:
        flags.append("Day-one room" if housing else "Housing benefit unconfirmed")
        if rent_pm is None:flags.append("Rent")
        if not finite(j.get("fees")):flags.append("Move-in costs")
    if j.get("specialty"):flags.append("Technical experience")
    if not start or start<today:flags.append("Start date")
    flags+=["Guaranteed hours","First payday"]
    if j.get("remote"):flags.append("US location eligibility")
    rating={
        "housing": (14 if housing else 0)+(0 if rent_pm is None else 12 if rent_pm<=450 else 9 if rent_pm<=750 else 5 if rent_pm<=1000 else 2)
                 +(2 if housing and j.get("payroll_rent") else 0)+(2 if housing and j.get("fees")==0 else 0),
        "fit":(25 if trade else 22 if hands_on else 19 if train else 16)-(6 if j.get("specialty") else 0),
        "career":min(20,(0 if not wage else 16 if wage>=23 else 14 if wage>=20 else 12 if wage>=17 else 8)+
                   (4 if train else 2 if j.get("permanent") else 0)),
        "speed":0 if later else 12 if fast else 7 if start and start>=today else 0,
        "stability":(6 if j.get("permanent") else 0)+(4 if j.get("full_time") else 0)
    }
    if free_room:
        rating["housing"]=30 if meals else 28
    rating["stability"]=min(10,rating["stability"]+(4 if private_room else 0)+(2 if continuity else 0))
    if re.search(r"advancement|career growth|promotion|tuition",desc):rating["career"]=min(20,rating["career"]+2)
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
    elif mode:group="check"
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
             pay_timing=pay_timing(j),
             local_cash=bool(local and state=="listed" and not outdated and not (start and start<today) and not later and j.get("url") and ((j.get("start")=="ASAP" or (start and 0<=(start-today).days<=14)) or pay_timing(j) in ("daily","weekly"))),
             soon=bool(not outdated and not later and (j.get("start")=="ASAP" or (start and 0<=(start-today).days<=14))),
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
    if not description and row.get("content"):
        raw=html.unescape(re.sub(r"<[^>]*>"," ",html.unescape(str(row["content"]))))
        description=" ".join(raw.split())[:11000]
        if re.search(r"(?i)(?:housing|rent|apartment|rental) discount|discount(?:ed| on) (?:rent|housing|apartments)",description):
            pct=re.search(r"(\d{1,2}%) (?:on.site |employee )?(?:housing|rent|rental|apartment) discount",description,re.I)
            housing=(pct[1]+" rental discount advertised. " if pct else "Rental discount mentioned. ")+"Confirm eligibility, actual rent, unit availability and move-in costs."
            state="check"
        elif any(k in LOWERED(description) for k in HOUSING_TERMS):
            housing="Housing mentioned. Verify eligibility, rent and move-in date."
            state="check"
        if re.search(r"(?:hvac|epa|plumbing)",description,re.I):row={**row,"specialty":True}
    period="hr"
    pay=row.get("pay")
    if not pay and row.get("annual_pay"):
        pay=row.get("annual_pay")
        period="yr"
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
        if m:
            prefix=(label or description)[max(0,m.start()-12):m.start()].lower()
            if re.search(r"(?:up to|max(?:imum)?)\s*$",prefix):
                label=label or "Up to "+m.group(0)
            elif "up to" not in label.lower():
                wage=float(m.group(1));label=label or m.group(0)
    if not pay and re.search(r"\bstipend\b|\bconflicting (?:pay|wages)\b",description,re.I):
        label=""; wage=None
    if remote and ((period=="yr" and any(finite(n) and n<1000 for n in (row.get("salary_min"),row.get("salary_max"))))
                   or period=="period unknown" or (period=="hr" and (row.get("salary_max") or 0)>300)):
        # Older remote feeds marked low figures as annual. Do not guess the unit.
        label=""; wage=None
    if origin not in ("manual","scout","remote"):
        description=description[:1850]
    j={k:row.get(k) for k in ("start","end","deadline","terms","requirements","rent","fees","hours","specialty","training","permanent","full_time","parking","payroll_rent")}
    j.update(title=title,company=company,location=location,description=description,url=url,housing=housing[:1000],
             lodging_mode=lodging_mode(row,description) if not remote else "",payroll=str(row.get("payroll") or "")[:65],
             source_url=safe_url(row.get("source")),housing_url=safe_url(row.get("housing_url")),
             source=str(row.get("source") or "Company") if remote else "Regional scout" if origin=="scout" else origin,
             origin=origin,region=NAMES.get(row.get("region"),region_for(location)),remote=remote,
             state=state,checked=row.get("checked") or str(row.get("updated_at") or "")[:10],pay=label,hourly=wage)
    if gate(j):return None
    if not remote and origin not in ("scout","manual") and j["region"]=="Unclassified":return None
    j["key"]="|".join(LOWERED(x) for x in (title,company,location))[:590]
    if row.get("id") and origin=="scout":j["id"]=row["id"]
    j=rank(j,today)
    if origin=="manual" and not j["housing_signal"] and not j["lodging_mode"] and j["group"]!="local":return None
    if origin not in ("manual","scout","remote") and j["group"]!="local":
        j["group"]="employer"
        j["tier"]="Check terms"
    return j


def combine(streams,today=None):
    jobs=[];seen=set();rejected=duplicates=0
    for origin,rows in streams:
        for row in rows:
            try:j=normalize(row,origin,today)
            except (AttributeError,ValueError,TypeError,KeyError,IndexError,OverflowError):j=None
            if not j:
                rejected+=1;continue
            if origin not in ("scout","remote") and j["group"]!="local" and not j["housing_signal"]:
                rejected+=1;continue
            # A single employer portal may list several different roles.
            key=re.sub("[^a-z0-9]+","",j["key"])
            u=(j["url"],LOWERED(j["title"]),LOWERED(j["location"]))
            if key in seen or u in seen:
                duplicates+=1; continue
            seen.update([key,u]);jobs.append(j)
    order=["matches","check","later","employer","local","remote"]
    jobs.sort(key=lambda j:(order.index(j["group"]),0 if j["group"]=="matches" and j["monthly_rent"]==0 else 1,-j["score"],-j["breakdown"]["fit"],j["title"]))
    return jobs,rejected,duplicates

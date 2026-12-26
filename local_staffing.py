"""Read-only local employer records from a public WordPress job API."""
import html
import re
from urllib.parse import urlencode, urlsplit

from match import LOCAL_TERMS, safe_url

SOURCE = 'Diverse Staffing'
BASE = 'https://www.diversestaffing.com/wp-json/wp/v2/job'
AREAS = ('Indianapolis', 'Fishers', 'Carmel', 'Noblesville', 'Westfield', 'Whitestown', 'Brownsburg')


def query_url(area):
    return BASE+'?'+urlencode({'search':area,'per_page':100,'_fields':'id,link,title,content,date,status'})


def plain(value):
    return html.unescape(re.sub(r'<[^>]*>', ' ', html.unescape(str(value or ''))))


def records(rows, today):
    """Require an explicit local location, published job and exact employer URL.

    A weekly-pay statement on the posting is a lead, not a promised deposit date.
    We do not interpret agency-wide same-day placement ads as a job start date.
    """
    out=[]
    for r in rows:
        if not isinstance(r,dict) or r.get('status') not in (None,'publish'):
            continue
        link=safe_url(r.get('link'))
        if not link or urlsplit(link).hostname not in ('www.diversestaffing.com','diversestaffing.com') or not urlsplit(link).path.startswith('/jobs/'):
            continue
        if not isinstance(r.get('title'),dict) or not isinstance(r.get('content'),dict):continue
        raw=r['content'].get('rendered','')
        # Treat HTML explicit line breaks as field boundaries.
        lines=plain(re.sub(r'<(?:br\s*/?|/p|/li|/div)>','\n',str(raw),flags=re.I))
        loc=re.search(r'(?:^|\n)\s*(?:Job )?Location:\s*([^\n]+)',lines,re.I)
        if not loc:continue
        exact=re.fullmatch(r'([A-Za-z .-]+),\s*(?:IN|Indiana)(?:\s+\d{5})?\s*',loc[1].strip(),re.I)
        if not exact or exact[1].strip().casefold() not in LOCAL_TERMS:continue
        description=' '.join(lines.split())
        if re.search(r'\b(?:position (?:is|has been) filled|no longer accepting|applications closed|job closed)\b',description,re.I):continue
        payline=re.search(r'(?:^|\n)\s*(?:Starting )?Pay(?: Rate)?:\s*([^\n]+)',lines,re.I)
        pay=payline[1].strip()[:120] if payline else ''
        # Avoid extracting an hourly wage from ambiguous flat rates, bonuses,
        # or the boilerplate in a job description.
        if not re.search(r'\$\d+(?:\.\d+)?(?:\s*[-–]\s*\$?\d+(?:\.\d+)?)?\s*(?:/|per )\s*(?:hour|hr)\b',pay,re.I):pay=''
        if not pay:
            # The source's "Pay Rate: $16.00" may omit the interval. Don't guess.
            continue
        payroll='Weekly pay' if re.search(r'\bpaid every week\b|\bweekly (?:pay|direct deposit)\b',description,re.I) and not re.search(r'\b(?:not eligible for weekly pay|weekly pay not available)\b',description,re.I) else ''
        if not payroll:continue
        position=re.search(r'(?:^|\n)\s*Job Position:\s*([^\n]+)',lines,re.I)
        title=' '.join((position[1] if position else plain(r['title'].get('rendered',''))).split())[:300]
        if not title:continue
        out.append({'title':title,'company':SOURCE,'location':exact[1].strip().title()+', IN','url':link,
                    'description':description[:10000], 'pay':pay, 'payroll':payroll, 'checked':str(today), 'state':'listed'})
    return out

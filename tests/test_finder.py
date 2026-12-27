import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient
import main
from match import combine, normalize, safe_url, LOCAL

TODAY=datetime.now(LOCAL).date()
TS=datetime.now(timezone.utc).isoformat()
ROW={"employer":"Lodge","title":"Facilities Maintenance","location":"Salida, CO","checked":str(TODAY),"state":"listed",
     "region":"RM","housing":"Staff room", "url":"https://example.org/jobs","rent":[200,300,"fortnight"],"pay":[20,23],
     "terms":"Permanent maintenance","requirements":"GED. CDL preferred.","permanent":True,"full_time":True}
FEED={"version":1,"regions":list(main.NAMES),"as_of":TS,"jobs":[ROW]}

class Finder(unittest.TestCase):
    def setUp(self):
        p=patch.dict(main.state,regional=copy.deepcopy(FEED),engine="running",via="company")
        p.start();self.addCleanup(p.stop)
        self.client=TestClient(main.app,base_url="https://testserver")
    def test_coverage_not_inferred(self):
        data=main.opportunities()
        self.assertEqual(len(data["coverage"]),7)
        self.assertEqual(sum(data["regions"].values()),1)
        self.assertEqual(data["jobs"][0]["monthly_rent"],650)
        self.assertEqual(data["jobs"][0]["pay"],"$20–$23/hr")
        self.assertEqual(data["jobs"][0]["company"],"Lodge")
        self.assertEqual(data["jobs"][0]["group"],"matches")
    def test_same_portal_different_jobs(self):
        jobs,_,dups=combine([("scout",[ROW,{**ROW,"url":ROW["url"]+"?utm_source=1"},{**ROW,"title":"Maintenance Crew"}])])
        self.assertEqual((len(jobs),dups),(2,1))
    def test_reject_unsafe_expired_and_ineligible(self):
        for u in ("javascript:alert(4)","https://foo@bar.com","https://indeed.com/f","http://bad.org","https://127.0.0.1/job","https://test.org/?token=foo"):
            self.assertFalse(safe_url(u))
        for change in ({"state":"closed"},{"end":str(TODAY-timedelta(days=1))},{"title":"Software Developer"},
                       {"requirements":"Current CDL required."},{"title":"Sales Manager"},{"terms":"Commission only"}):
            self.assertIsNone(normalize({**ROW,**change}),str(change))
    def test_uncertain_housing(self):
        for text in ["No employee housing.","Maintenance of employee housing","Staff housing is not provided"]:
            j=normalize({**ROW,"housing":None,"terms":text})
            self.assertFalse(j["housing_signal"])
            self.assertIsNone(j["monthly_rent"])
            self.assertEqual(j["group"],"check")
        self.assertIsNone(normalize({**ROW,"rent":None})["monthly_rent"])
        self.assertEqual(normalize({**ROW,"rent":[0,0,"week"]})["monthly_rent"],0)
    def test_hold_later_or_unverified(self):
        for change in ({"state":"check"},{"checked":str(TODAY-timedelta(days=9))},{"pay":None}):
            self.assertEqual(normalize({**ROW,**change})["group"],"check")
        self.assertEqual(normalize({**ROW,"start":str(TODAY+timedelta(days=90))})["group"],"later")
        main.state["regional"]["as_of"]=(datetime.now(timezone.utc)-timedelta(hours=6)).isoformat()
        self.assertTrue(main.opportunities()["stale"])
        self.assertEqual(main.opportunities()["jobs"][0]["group"],"check")
    def test_remote_and_local(self):
        self.assertEqual(normalize({**ROW,"location":"USA","source":"Jobicy","title":"Customer Service Representative"},"remote")["group"],"remote")
        self.assertIsNone(normalize({**ROW,"location":"France"},"remote"))
        self.assertEqual(normalize({**ROW,"location":"Carmel, IN","housing":None})["group"],"local")
        self.assertEqual(normalize({**ROW,"location":"Carmel, CA","housing":None})["group"],"check")
    def test_training_discount_no_pay_fabrication(self):
        row={**ROW,"title":"Maintenance Technician - Make Ready","pay":None,"housing":None,"terms":"",
             "rent":None,"requirements":"","content":"Up to $26/hr. Rent discount. No HVAC certification required if willing to train."}
        job=normalize(row,"Example")
        self.assertEqual(job["pay"],"Up to $26/hr")
        self.assertIsNone(job["hourly"])
        self.assertIsNone(normalize({**row,"title":"Bilingual Sr. Janitorial Operations Manager"},"Example"))
        self.assertIsNone(normalize({**row,"title":"Associate - Asset Management (Hospitality)"},"Example"))
        job=normalize({**row,"content":"Starting at $20/hour. 25% rent discount."},"Example")
        self.assertEqual(job["hourly"],20)
        self.assertIn("25%",job["housing"])
    def test_remote_rejects_specialist_and_dubious_units(self):
        record={**ROW,"location":"USA","source":"Jobicy","title":"Operations Coordinator",
                "pay":None,"salary_min":14,"salary_max":20,"salary_period":"year"}
        self.assertEqual(normalize(record,"remote")["pay"],"")
        self.assertIsNone(normalize({**record,"title":"Pharmacy Technician"},"remote"))
        self.assertIsNone(normalize({**record,"title":"Water Facilities Technical Leader"},"remote"))
    def test_discount_stays_separate(self):
        r=normalize({**ROW,"housing":None,"terms":"","requirements":"","content":"40% on-site housing discount",
                     "rent":None,"pay":None},"Example employer")
        self.assertEqual(r["group"],"employer")
        self.assertIn("discount",r["housing"])
    def test_free_board_with_no_confirmed_start(self):
        r=normalize({**ROW,"title":"Housekeeper","housing":"Free private room with three meals a day",
                     "rent":[0,0,"month"],"full_time":False,"permanent":False,"pay":[18,18]})
        self.assertEqual(r["monthly_rent"],0)
        self.assertIn("Start date",r["missing"])
        self.assertEqual(r["breakdown"]["speed"],0)
        self.assertEqual(r["breakdown"]["housing"],30)
        self.assertEqual(r["group"],"matches")
    def test_manual(self):
        body={"title":"Maintenance Worker","company":"Farm","pay":"$20/hr","location":"Salida, CO","housing":"Staff housing"}
        response=self.client.post("/score",json=body).json()
        self.assertEqual(response["job"]["hourly"],20)
        self.assertEqual(response["job"]["group"],"check")
    def test_no_session_leaks(self):
        r=self.client.get("/api/owner/profile",headers={"X-New-Life":"board"})
        self.assertEqual(r.status_code,401)
        response=httpx.Response(200,json={"session":"12345."+"a"*64})
        with patch.object(main,"forward",AsyncMock(return_value=response)):
            r=self.client.post("/api/owner/login",json={"code":"abc"},headers={"X-New-Life":"board"})
            self.assertEqual(r.json(),{"ok":True})
            self.assertIn("HttpOnly",r.headers["set-cookie"])
            self.assertIn("Secure",r.headers["set-cookie"])
            self.assertEqual(self.client.get("/api/owner/profile",headers={"X-New-Life":"board","Sec-Fetch-Site":"cross-site"}).status_code,403)
    def test_recovery(self):
        import asyncio
        with patch.object(main,'fetch',AsyncMock(side_effect=[ValueError(),FEED])):
            asyncio.run(main.refresh())
            self.assertEqual(main.state["via"],"scout fallback")
        with patch.object(main,'fetch',AsyncMock(side_effect=ValueError())):
            asyncio.run(main.refresh())
            self.assertEqual(main.opportunities()["regional_received"],1)
            self.assertIn("Showing the last good report",main.opportunities()["errors"])
    def test_public_posting_identification(self):
        from verification import target,evidence
        row={**ROW,"id":"aramark-123456","url":"https://careers.aramark.com/job/maintenance/lodge-ut/123456/","rent":[0,0,"month"]}
        page="123456 Apply <span>Now</span> Facilities Maintenance $20.00/hr to $23/hr Free room &amp; board and meals"
        self.assertEqual(evidence(row,page),"posting found")
        self.assertEqual(evidence(row,page.replace("123456","123455")),"unknown")
        self.assertEqual(evidence(row,page.replace("23","24")),"unknown")
        self.assertEqual(evidence(row,page+" position has been filled"),"recheck")
        self.assertFalse(target("https://careers.aramark.com/job/other/job/123456/?access=1"))
        self.assertFalse(target("https://example.com/job/other/job/123456/"))
        self.assertFalse(target("https://careers.aramark.com/job/../other/123456/"))
    def test_stale_report_rechecks_individual_postings(self):
        from verification import identity
        row={**ROW,"id":"vail-123456"}
        main.state["regional"]["jobs"]=[row]
        main.state["regional"]["as_of"]=(datetime.now(timezone.utc)-timedelta(hours=6)).isoformat()
        for result,age_h,group in [("posting found",1,"matches"),("recheck",1,"check"),("posting found",6,"check")]:
            main.state["postings"]={identity(row):(datetime.now(timezone.utc)-timedelta(hours=age_h),result)}
            report=main.opportunities()
            self.assertTrue(report["stale"])
            self.assertEqual(report["jobs"][0]["group"],group)
        main.state["regional"]["as_of"]=TS
        main.state["postings"]={identity(row):(datetime.now(timezone.utc),"recheck")}
        self.assertEqual(main.opportunities()["jobs"][0]["group"],"check")
    def test_rolling_application_window(self):
        from verification import evidence
        row={**ROW,"id":"vail-123456","url":"https://jobs.vailresortscareers.com/vail/job/Facilities-Maintenance/1234567890/"}
        body="Facilities Maintenance · Apply now · 123456 · $20.00 - $23.00 per hour · Housing Avail<span>ability:</span> Yes. Accepting applications until the position is filled."
        self.assertEqual(evidence(row,body),"posting found")
        self.assertEqual(evidence(row,body+" This position is filled."),"recheck")
        self.assertEqual(evidence(row,body.replace("Yes","No")),"unknown")
    def test_lodging_is_not_a_rental_unit(self):
        for mode,description,signal in [
            ("paid_hotel","Company pays for hotel rooms during projects",True),
            ("reimbursed","Hotel costs reimbursed on payroll",False),
            ("allowance","Per diem for lodging",False),("unknown","Book your own lodging",False)]:
            job=normalize({**ROW,"lodging_mode":mode,"housing":description,"rent":[0,0,"week"]})
            self.assertEqual(job["lodging_mode"],mode)
            self.assertEqual(job["housing_signal"],signal)
            self.assertIsNone(job["monthly_rent"])
            self.assertEqual(job["group"],"check")
        self.assertEqual(normalize({**ROW,"lodging_mode":"paid_hotel","housing":"Hotel is reimbursed"})["lodging_mode"],"reimbursed")
        self.assertEqual(normalize({**ROW,"housing":"Staff lodging provided","rent":[0,0,"month"]})["monthly_rent"],0)
    def test_near_term_is_recent_and_still_ahead(self):
        for offset in [-1,0,14,15,31]:
            job=normalize({**ROW,"start":str(TODAY+timedelta(days=offset))})
            self.assertEqual(job["soon"],0<=offset<=14)
        self.assertTrue(normalize({**ROW,"start":"ASAP"})["soon"])
        self.assertFalse(normalize({**ROW,"start":"ASAP","checked":str(TODAY-timedelta(days=8))})["soon"])
        self.assertFalse(normalize({**ROW,"terms":"Immediate start?"})["soon"])
    def test_retail_not_commission(self):
        self.assertIsNotNone(normalize({**ROW,"title":"Retail Sales Stocker"}))
        self.assertIsNotNone(normalize({**ROW,"title":"Retail Sales Worker"}))
        self.assertIsNone(normalize({**ROW,"title":"Retail Sales Worker","terms":"Commission only"}))
        self.assertIsNone(normalize({**ROW,"title":"Sales Manager"}))
    def test_salary_and_conflicting_stipend_are_not_hourly(self):
        salary=normalize({**ROW,"pay":None,"annual_pay":[60000,72000],"payroll":"Every two weeks"})
        self.assertEqual(salary["pay"],"$60,000–$72,000/yr")
        self.assertEqual(salary["payroll"],"Every two weeks")
        self.assertIsNone(salary["hourly"])
        stipend=normalize({**ROW,"pay":None,"terms":"Conflicting wages, $8–$15/hr and stipend listed"})
        self.assertIsNone(stipend["hourly"])
        self.assertFalse(stipend["pay"])
        self.assertEqual(stipend["group"],"check")

    def test_quick_local_pay_is_recent_and_explicit(self):
        row={**ROW,'location':'Westfield, IN','housing':None,'start':None,'payroll':'Next-day pay'}
        j=normalize(row)
        self.assertTrue(j['local_cash']);self.assertEqual(j['pay_timing'],'daily')
        for text in ('Biweekly pay', 'Ask about daily pay?', 'Daily pay not offered', 'Weekly pay may be available'):
            self.assertFalse(normalize({**row,'payroll':text})['local_cash'])
        self.assertFalse(normalize({**row,'checked':str(TODAY-timedelta(days=8))})['local_cash'])
        self.assertFalse(normalize({**row,'start':str(TODAY+timedelta(days=40))})['local_cash'])
        self.assertFalse(normalize({**row,'state':'check'})['local_cash'])
        self.assertFalse(normalize({**row,'location':'Westfield, MA'})['local_cash'])
        self.assertTrue(normalize({**row,'payroll':'','start':'ASAP'})['local_cash'])

    def test_answer_proxy_requires_session(self):
        url='/api/owner/answer';body={'job':{'title':'Painter','company':'Example'},'question':'First name'}
        self.assertEqual(self.client.post(url,json=body,headers={'X-New-Life':'board'}).status_code,401)
        with patch.object(main,'forward',AsyncMock(return_value=httpx.Response(200,json={'status':'matched','value':'Sample'}))) as f:
            self.client.cookies.set(main.COOKIE,'12345.'+'a'*64)
            response=self.client.post(url,json=body,headers={'X-New-Life':'board'})
            self.assertEqual(response.json(),{'status':'matched','value':'Sample'})
            self.assertEqual(f.await_args.args[1],'/owner/answer')

    def test_local_source_uses_explicit_location_and_weekly_pay(self):
        from local_staffing import records
        html='<p>Location: Indianapolis, IN 46256<br />Pay Rate: $21.49 per hour<br />Shift: First</p><p>Paid every week.</p>'
        row={'link':'https://www.diversestaffing.com/jobs/laborer/','title':{'rendered':'Construction Laborer'},'content':{'rendered':html},'status':'publish'}
        parsed=records([row],TODAY)
        self.assertEqual(len(parsed),1)
        job=normalize(parsed[0],'Diverse Staffing')
        self.assertEqual(job['hourly'],21.49)
        self.assertEqual(job['pay_timing'],'weekly');self.assertTrue(job['local_cash'])
        for bad in [html.replace('Indianapolis, IN','Indianapolis, IL'),html.replace('Paid every week.','Ask about pay.'),html.replace(' per hour',''), html+'<p>Position is filled</p>']:
            self.assertEqual(records([{**row,'content':{'rendered':bad}}],TODAY),[])


class ShortcutTests(unittest.TestCase):
    def test_shortcuts_recheck_without_mutating_cached_ranking(self):
        from verification import identity
        row={**ROW,"id":"test-role","start":"ASAP","rent":[0,0,"month"]}
        now=datetime.now(timezone.utc)
        feed={**FEED,"jobs":[row]}
        with patch.dict(main.state,regional=feed,engine="running",postings={},extras={},remote=[]):
            def job():
                return main.opportunities()["jobs"][0]
            self.assertTrue(job()["soon"])
            main.state["postings"]={identity(row):(now,"recheck")}
            self.assertTrue(job()["recheck_required"])
            self.assertEqual(job()["group"],"check")
            self.assertFalse(job()["soon"])
            self.assertEqual(job()["monthly_rent"],0)
            feed["as_of"]=(now-timedelta(hours=6)).isoformat()
            main.state["postings"]={}
            self.assertFalse(job()["soon"])
            main.state["postings"]={identity(row):(now,"posting found")}
            self.assertFalse(job()["recheck_required"])
            self.assertTrue(job()["soon"])
            main.state["engine"]="paused"
            self.assertFalse(job()["soon"])
            self.assertTrue(job()["recheck_required"])

    def test_unverified_asap_is_retained(self):
        row={**ROW,"start":"ASAP","state":"check"}
        with patch.dict(main.state,regional={**FEED,"jobs":[row]},engine="running",extras={},remote=[]):
            job=main.opportunities()["jobs"][0]
            self.assertTrue(job["recheck_required"])
            self.assertFalse(job["soon"])
            self.assertEqual(job["group"],"check")

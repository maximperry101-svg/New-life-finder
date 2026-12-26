# New Life Finder

Open the [mobile board](https://new-life-finder-production.up.railway.app/). The Filler root
and the Company's /new-life route return here. Keep this origin when using browser-only saves.

## Data flow

The two-hour regional scout updates scout.json and the daily financial reviewer updates
review.json. Both live beside the baseline openings.json on the
[regional-feed branch](https://github.com/maximperry101-svg/New-life-finder/tree/regional-feed).
Only changes and freshly checked records appear in each new report. The Company stores
the combined result, with timestamps per job. Each public file contains employer details only. The company worker checks it every ten minutes
and keeps its last valid snapshot on the volume. Finder refreshes from the company every three minutes,
falls back to the baseline and keeps stale rows under Verify first.
Every four hours, selected Aramark and Vail pages are checked for a matching requisition,
title, Apply button, posted wage and housing language. A fresh match can stay ranked through
a scout delay, but the regional timestamp stays unchanged. A positive page check never
overrides a deadline, the seven-day record limit or a missing qualification.
A report is stale after five hours. Coverage counts areas searched, separately from the number of usable leads.
Jobicy and Remotive are credited under Remote leads. The employer feed defaults to Olympus Property, Comstock, Waypoint, Ackermann Group, Berkshire Group, Weinstein Properties and Paragon Properties. Override with comma-separated GREENHOUSE_BOARDS
and SCOUT_FEEDS add validated employer board handles and trusted public JSON job feeds.
Do not add secrets to feed URLs. Private profile data belongs only in Filler and encrypted Company storage.

## Operations

Run python -m unittest discover -s tests and node --check board.js. Serve main:app with uvicorn on port 8000.
Use /health, /api/opportunities and the coverage button to check source age, worker connectivity and errors.
Use POST /score for manual review. The read-only public board never issues or returns application packets.
A one-use code or the owner's Filler WORKER_TOKEN establishes a secure same-origin session for 30 days.
Sign out on shared devices. Maybe and No work locally when signed out. Signed-in saves and generated packets
persist on the company volume. Do not change NL_ENCRYPTION_KEY without migrating the encrypted records.

The ranking uses housing 30, fit 25, pay and advancement 20, start 15, stability 10.
Best matches shows advertised zero-rent roles first, then ranks by score and trade fit. The rent comparison uses the high posted rent and a 35-hour illustration at the low wage.
It does not guarantee hours or a bed. The budget uses editable scenarios. Verify every assumption.
Submit on the employer site and record the employer's confirmation manually. No sending, paid AI,
automated employer form interaction or live trading is required for New Life.

## Phone shortcuts

The board accepts bookmark links for [near-term starts](https://new-life-finder-production.up.railway.app/?view=soon),
[zero advertised rent](https://new-life-finder-production.up.railway.app/?view=free),
[travel crews](https://new-life-finder-production.up.railway.app/?view=travel) and
[the private tracker](https://new-life-finder-production.up.railway.app/?view=saved).
These filters overlap. Near-term roles require a recent check and an explicit ASAP or start date within 14 days.
Travel roles distinguish paid hotels, reimbursement, allowances and unknown costs.
Confirm gaps between jobs and any first-night deposit. An annual salary or ambiguous stipend never feeds hourly budget math.
The signed-in tracker separates imported drafts and receipts. A recorded submission suppresses repeat suggestions.
Gmail links open a search. Delivery and employer replies require a separate check.
Use ?view=forms, ?view=mail and ?view=receipts to open separate private tracker filters.
Opening these links while signed out only offers the sign-in control and device-local records.
Run node --test tests/board.test.js for the navigation and private-state checks.

### Quick-pay local work and form assistance

Use `?view=cash` for recently listed local jobs with explicit quick starts or
advertised daily/weekly pay. A read-only Diverse Staffing public job feed checks
seven nearby places every six hours, requiring an explicit Indiana location,
hourly pay and weekly payroll statement. Verify shift availability, screening,
first payday and transportation costs; weekly payroll is not immediate cash.

Private application drafts now include a “Find an answer for any form field”
helper. Paste one question, review the suggested answer, then copy manually.
The Company proxies to the Filler using the existing private session; no AI
calls, submission, employer requests, or extra storage. Screening questions and
unknown or ambiguous fields are left for the applicant. Deploy Filler first,
then Company, then Finder. Old drafts and the copy list continue to work.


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

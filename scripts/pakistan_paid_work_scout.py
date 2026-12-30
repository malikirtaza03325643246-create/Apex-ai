#!/usr/bin/env python3
"""Read-only Pakistan paid-work scout. Checks official pages; never applies or submits."""
import json, re, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

SOURCES = [
    ("YPAI Data Annotator Pakistan", "https://freelancer.ypai.ai/jobs/openings/data-annotator-pk"),
    ("OpenTrain Urdu AI Trainer", "https://www.opentrain.ai/jobs/urdu-language-ai-trainer--cmxt8mxh9000007jmo20zi8xu/"),
    ("OpenTrain Urdu Video Labeling", "https://www.opentrain.ai/jobs/hard-worker--cmxxg1tki000608jya1tlp08s/"),
    ("Meridial Urdu Language Specialist", "https://job-boards.greenhouse.io/agency/jobs/4660048101"),
    ("micro1 Urdu Transcription", "https://jobs.micro1.ai/post/52e9965d-1d1d-4d85-b958-c020d7886867"),
    ("Saytica Urdu OCR Specialist", "https://saytica.io/careers"),
    ("Saytica Urdu Translator", "https://saytica.io/careers/contributor/urdu-translation"),
    ("Saytica Urdu Audio Transcriber", "https://saytica.io/careers"),
    ("Saytica Urdu Audio Collection", "https://saytica.io/careers/contributor/urdu-audio-data-collection"),
    ("NexOrbit Pakistan Data Annotation", "https://nexorbit.me/data-annotation-jobs-pakistan/"),
    ("Corpshore Jwuma Pakistan AI Data Work", "https://platform.corpshore.ai/pakistan"),
    ("The Dataa Pakistan Contributors", "https://www.thedataa.com/contributors.html"),
    ("LILT Urdu Content Writer", "https://jobs.ashbyhq.com/lilt-production/cd9f649b-3da7-493e-86d1-cdd36dd018a1"),
    ("LILT Balochi AI Training Contributor", "https://jobs.ashbyhq.com/lilt-production/a7d26bfa-802b-4d01-93a8-06ddc66eb9db/"),
    ("Saywin Urdu Transcription Editor", "https://www.mustakbil.com/jobs/job/1439235"),
    ("Perle Expert Urdu Audio Transcriber", "https://ats.rippling.com/de-DE/perle/jobs/2457f067-f5fd-4046-9736-530f1e46a528"),
    ("SuperAnnotate Urdu Language Expert", "https://cdn.careers.sh/en/company/superannotate/jobs/576925"),
]

class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","noscript"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript") and self.skip: self.skip -= 1
    def handle_data(self, data):
        if not self.skip and data.strip(): self.parts.append(data.strip())

def classify(plain):
    """Conservative page-level flags; never treat page text as task-level permission."""
    low = plain.lower()
    human = bool(re.search(
        r"human[- ]authored|do not use ai|no ai tools|without ai|record your voice|"
        r"recording contributor|selfie video|take a selfie|identity verification|"
        r"government id|written consent|own original text|original writing|"
        r"native[- ]level.{0,50}(judg|writer|speaker)", low))
    ai_no = bool(re.search(r"do not use ai|no ai tools|without ai|ai tools? (?:are )?not allowed|upload.{0,80}ai tools|including ai tools", low))
    payout = []
    for term in ("bank transfer", "mobile wallet", "jazzcash", "easypaisa", "raast",
                 "wise", "payoneer", "paypal", "usdc"):
        if term in low: payout.append(term)
    pay_match = re.search(r"(?:PKR|USD|BDT)\s?[\d,]+(?:\.\d+)?(?:\s?(?:per|/)[^.;]{0,55})?", plain, re.I)
    country = "YES" if "pakistan" in low else "UNKNOWN"
    return {"country_signal": country,
            "ai_policy": "NO" if ai_no else "UNKNOWN",
            "human_action": "YES" if human else "UNKNOWN",
            "payout_terms_seen": payout,
            "rate_text_seen": pay_match.group(0)[:120] if pay_match else "",
            "automation_verdict": "BLOCKED_AI_PROHIBITED" if ai_no else ("OWNER_ACTION_REQUIRED" if human else "UNKNOWN_HOLD")}

def check(name,url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; ApexWorkScout/2.0)"})
    try:
        with urllib.request.urlopen(req,timeout=20) as res:
            body=res.read(2_000_000).decode("utf-8","replace"); code=res.status; final=res.geturl()
        p=Text(); p.feed(body); plain=re.sub(r"\s+"," "," ".join(p.parts))
        hints=[]
        for pat in (r"(?i)apply now",r"(?i)apply for this job",r"(?i)Pakistan",r"(?i)Urdu",r"(?i)closed",r"(?i)no longer accepting",r"(?i)not accepting",r"(?i)do not use AI",r"(?i)payment.{0,80}"):
            m=re.search(pat,plain)
            if m: hints.append(plain[max(0,m.start()-100):m.end()+180])
        closed=bool(re.search(r"(?i)(job is no longer available|no longer accepting applications|position has been filled|this job has expired)",plain))
        flags=classify(plain)
        return {"name":name,"url":url,"final_url":final,"http_status":code,"page_chars":len(plain),
                "page_signal":"possible_open_page" if code==200 and not closed else ("closed_signal" if closed else "needs_review"),
                **flags,"evidence":hints[:8],"checked_utc":datetime.now(timezone.utc).isoformat(),
                "warning":"Page text is not proof of a live vacancy, individual eligibility, permission to use AI, task allocation, or payment."}
    except Exception as e:
        return {"name":name,"url":url,"page_signal":"check_failed","error":str(e),
                "checked_utc":datetime.now(timezone.utc).isoformat(),
                "warning":"A failed fetch is not evidence that the platform has no work."}

def main():
    results=[check(n,u) for n,u in SOURCES]
    Path("reports").mkdir(exist_ok=True)
    Path("reports/pakistan-paid-work.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# Pakistan paid-work source check","",f"Checked: {datetime.now(timezone.utc).isoformat()}","",
           "> Read-only official-page checks. No account was accessed, no application submitted, and no work or income is claimed. UNKNOWN means HOLD.",""]
    for r in results:
        lines += [f"## {r['name']}",f"- Signal: **{r['page_signal']}**",f"- Listing: {r['url']}",f"- HTTP: {r.get('http_status','not available')}",
                  f"- Pakistan signal: {r.get('country_signal','UNKNOWN')}",f"- AI policy: {r.get('ai_policy','UNKNOWN')}",
                  f"- Human action: {r.get('human_action','UNKNOWN')}",f"- Automation: {r.get('automation_verdict','UNKNOWN_HOLD')}",
                  f"- Payout terms seen: {', '.join(r.get('payout_terms_seen',[])) or 'not found'}",
                  f"- Rate text seen: {r.get('rate_text_seen') or 'not found'}"]
        for e in r.get("evidence",[]): lines.append(f"- Evidence: {e}")
        if r.get("error"): lines.append(f"- Error: {r['error']}")
        lines.append("")
    Path("reports/pakistan-paid-work.md").write_text("\n".join(lines),encoding="utf-8")
    print("\n".join(f"{r['name']}: {r['page_signal']} | {r.get('automation_verdict','UNKNOWN_HOLD')}" for r in results))
if __name__=="__main__": main()

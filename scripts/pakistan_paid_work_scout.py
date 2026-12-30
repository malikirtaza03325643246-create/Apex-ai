#!/usr/bin/env python3
"""Read-only Pakistan paid-work scout. Checks official listing pages; never applies or submits."""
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
    ("Saytica Urdu Contributor Program", "https://saytica.io/careers"),
    ("NexOrbit Pakistan Data Annotation", "https://nexorbit.me/data-annotation-jobs-pakistan/"),
    ("Corpshore Jwuma Pakistan AI Data Work", "https://platform.corpshore.ai/pakistan"),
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

def check(name,url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; ApexWorkScout/1.0)"})
    try:
        with urllib.request.urlopen(req,timeout=20) as res:
            body=res.read(2_000_000).decode("utf-8","replace"); code=res.status; final=res.geturl()
        p=Text(); p.feed(body); plain=re.sub(r"\s+"," "," ".join(p.parts))
        hints=[]
        for pat in (r"(?i)apply now",r"(?i)apply for this job",r"(?i)Pakistan",r"(?i)Urdu",r"(?i)closed",r"(?i)no longer accepting",r"(?i)not accepting"):
            m=re.search(pat,plain)
            if m: hints.append(plain[max(0,m.start()-100):m.end()+180])
        closed=bool(re.search(r"(?i)(job is no longer available|no longer accepting applications|position has been filled|this job has expired)",plain))
        return {"name":name,"url":url,"final_url":final,"http_status":code,"page_chars":len(plain),
                "page_signal":"possible_open_page" if code==200 and not closed else ("closed_signal" if closed else "needs_review"),
                "evidence":hints[:5],"checked_utc":datetime.now(timezone.utc).isoformat()}
    except Exception as e:
        return {"name":name,"url":url,"page_signal":"check_failed","error":str(e),
                "checked_utc":datetime.now(timezone.utc).isoformat()}

def main():
    results=[check(n,u) for n,u in SOURCES]
    Path("reports").mkdir(exist_ok=True)
    Path("reports/pakistan-paid-work.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# Pakistan paid-work page check","",f"Checked: {datetime.now(timezone.utc).isoformat()}","",
           "> Read-only page checks only. HTTP 200 does not prove a vacancy is open, Pakistan eligibility, task allocation, acceptance, or payment. No account was accessed and no application was submitted.",""]
    for r in results:
        lines += [f"## {r['name']}",f"- Signal: **{r['page_signal']}**",f"- Listing: {r['url']}",f"- HTTP: {r.get('http_status','not available')}"]
        for e in r.get("evidence",[]): lines.append(f"- Page evidence: {e}")
        if r.get("error"): lines.append(f"- Error: {r['error']}")
        lines.append("")
    Path("reports/pakistan-paid-work.md").write_text("\n".join(lines),encoding="utf-8")
    print("\n".join(f"{r['name']}: {r['page_signal']}" for r in results))
if __name__=="__main__": main()

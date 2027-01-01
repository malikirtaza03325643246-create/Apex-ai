"""Generate one task-specific specialist profile for every row in the AI role catalogue.

These are configured profiles using the available Apex AI provider, not 1,000 separately
trained models. Profiles cannot confer credentials, lived experience, hardware, accounts,
or external permissions.
"""
import csv
import re
from functools import lru_cache
from pathlib import Path

CSV_PATH = Path(__file__).parent / "data" / "ai_role_catalog_2027.csv"
TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.-]{1,}", re.I)
HUMAN_FLAGS = re.compile(
    r"\b(onsite|in.person|field work|selfie|voice recording|video recording|"
    r"physical inspection|licensed|certified|identity verification|personal account|"
    r"post from your account|production credentials|live deployment)\b", re.I)
HIGH_STAKES = re.compile(r"\b(clinical|medical diagnosis|legal representation|financial advice|"
                         r"custody|sign transaction|private key|seed phrase|money transfer)\b", re.I)

@lru_cache(maxsize=1)
def all_specialists():
    if not CSV_PATH.exists():
        return ()
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out = []
    for row in rows:
        title = (row.get("Role_or_Task_Title") or "").strip()
        if not title:
            continue
        skills = tuple(x.strip() for x in re.split(r"[,;/|]", row.get("Key_Skills_Stack") or "") if x.strip())
        out.append({
            "id": "role-" + str(row.get("Rank", len(out) + 1)).zfill(4),
            "rank": row.get("Rank", ""),
            "title": title,
            "category": (row.get("Category") or "").strip(),
            "focus": (row.get("Specialization_Focus") or "").strip(),
            "skills": skills,
            "engagement": (row.get("Engagement_Model") or "").strip(),
            "pay_benchmark_unverified": (row.get("Estimated_Pay_Benchmark") or "").strip(),
        })
    return tuple(out)

def _tokens(value):
    return {x.lower() for x in TOKEN.findall(str(value or "")) if len(x) > 2}

def match(task_text):
    """Rank catalogue profiles by title/focus/skill overlap with a task description."""
    query = _tokens(task_text)
    if not query:
        return None
    best, best_score = None, 0.0
    for p in all_specialists():
        title = _tokens(p["title"])
        focus = _tokens(p["focus"])
        skills = set().union(*(_tokens(x) for x in p["skills"])) if p["skills"] else set()
        score = (3.0 * len(query & title) + 1.6 * len(query & focus) + 1.2 * len(query & skills))
        score /= max(1.0, (len(title) + len(focus) + len(skills)) ** 0.5)
        if score > best_score:
            best, best_score = p, score
    if best is None or best_score < 0.65:
        return None
    return dict(best, match_score=round(best_score, 3))

def specialist_prompt(task_text):
    """Return a bounded, honest prompt for the best-matching catalogue role."""
    p = match(task_text)
    if not p:
        return None
    flags = []
    if HUMAN_FLAGS.search(str(task_text or "")):
        flags.append("Human presence, identity, personal account, hardware or production access may be required.")
    if HIGH_STAKES.search(str(task_text or "")):
        flags.append("High-stakes, financial custody, legal/medical or transaction activity must not be performed.")
    skills = ", ".join(p["skills"]) or "No skills listed in source catalogue"
    return {
        "profile": p,
        "prompt": (
            "Act as the task-specific drafting specialist for the role: " + p["title"] + ".\n"
            "Category: " + p["category"] + ". Focus: " + p["focus"] + ".\n"
            "Relevant listed skills: " + skills + ".\n"
            "Produce only work you can actually create and verify with the tools available in this run. "
            "Do not claim qualifications, employment history, certifications, access, testing, research, "
            "or results that were not actually verified. Do not perform identity actions, post as the user, "
            "sign or send transactions, handle private keys, spend funds, or bypass platform restrictions. "
            "If the task requires missing tools, human presence, credentials, or unverifiable facts, "
            "return not-doable and explain the blocker. Catalogue pay figures are unverified estimates, "
            "not offers or guaranteed compensation.\nTask: " + str(task_text or "")[:12000]
        ),
        "blockers": flags,
    }

def summary():
    profiles = all_specialists()
    return {"catalog_rows": len(profiles), "specialist_profiles": len(profiles),
            "unique_titles": len({p["title"].casefold() for p in profiles}),
            "note": "Profiles share configured Apex AI providers; they are not separately trained models."}

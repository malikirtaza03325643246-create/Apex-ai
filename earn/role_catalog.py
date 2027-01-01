"""Role catalogue matcher and honest capability gate for the 2027 AI role CSV.

The catalogue is a taxonomy, not a vacancy feed. This module maps task language
onto existing Apex specialists and flags work requiring tools or human presence.
"""
import csv
import re
from pathlib import Path

CSV_PATH = Path(__file__).parent / "data" / "ai_role_catalog_2027.csv"

# These are the specialist implementations currently present in agents.ROLES.
# A mapping means Apex can prepare a draft, not that every external action is available.
FAMILIES = [
    ("crypto", r"\b(blockchain|crypto|web3|solidity|smart contract|defi|evm|token)\b"),
    ("coding", r"\b(software|developer|programmer|full.stack|backend|frontend|python|javascript|devops|cloud engineer|machine learning engineer)\b"),
    ("translation", r"\b(translat|locali[sz]|language specialist|linguist|urdu|punjabi|hindi)\b"),
    ("transcription", r"\b(transcri|caption|subtitle|speech.to.text|audio annotat)\b"),
    ("qa", r"\b(quality|evaluation|evaluator|safety|red.team|model assessment|testing|benchmark)\b"),
    ("data", r"\b(data analys|data scientist|data engineer|analytics|statistic|research analyst|dataset)\b"),
    ("spreadsheet", r"\b(spreadsheet|excel|business intelligence|reporting analyst)\b"),
    ("automation", r"\b(agent|orchestrat|automation|workflow|integration|rag|retrieval.augmented)\b"),
    ("research", r"\b(research|market intelligence|literature|policy analyst)\b"),
    ("marketing", r"\b(marketing|seo|growth|advertis|social media strategist|brand)\b"),
    ("support", r"\b(customer support|customer success|helpdesk|technical support)\b"),
    ("document", r"\b(documentation|technical writer|proposal writer|report writer)\b"),
    ("writing", r"\b(content writer|copywriter|editor|communications|content strategist)\b"),
]

HUMAN_OR_EXTERNAL = re.compile(
    r"\b(in.person|onsite|field work|phone call|voice recording|video recording|"
    r"camera|selfie|physical|licensed|certified|clinical|surgeon|lawyer|"
    r"personal account|post from your account|identity verification|"
    r"live deployment|production access|manage client account)\b", re.I
)

def rows():
    if not CSV_PATH.exists():
        return []
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))

def catalog_summary():
    data = rows()
    mapped = {}
    unsupported = []
    for row in data:
        title = str(row.get("Role_or_Task_Title") or "")
        focus = str(row.get("Specialization_Focus") or "")
        category = str(row.get("Category") or "")
        haystack = " ".join((title, focus, category))
        role = next((name for name, pattern in FAMILIES if re.search(pattern, haystack, re.I)), None)
        if role:
            mapped[role] = mapped.get(role, 0) + 1
        else:
            unsupported.append(title)
    return {"catalog_rows": len(data), "mapped_rows": sum(mapped.values()),
            "unmapped_rows": len(unsupported), "mapped_by_specialist": mapped,
            "unmapped_examples": unsupported[:30]}

def route(task_text):
    """Return an existing Apex specialist, or None when no honest mapping exists."""
    text = str(task_text or "")
    for role, pattern in FAMILIES:
        if re.search(pattern, text, re.I):
            return role
    return None

def assess(task_text):
    role = route(task_text)
    blockers = []
    if role is None:
        blockers.append("No implemented Apex specialist matches this task.")
    if HUMAN_OR_EXTERNAL.search(str(task_text or "")):
        blockers.append("Task appears to require a human, personal account, certification, physical media, or external production access.")
    return {"specialist": role, "draft_capable": bool(role) and not blockers,
            "blockers": blockers}

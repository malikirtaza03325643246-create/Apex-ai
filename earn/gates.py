"""Hard rules checked before any model sees a paid task. A match blocks the task; no score overrides it."""
import re

RULES = [
    ("asks for money or a stake", r"\b(pay|send|make) (a |an )?(deposit|fee)\b|\bdeposit required\b|\bstak(e|ing)\b|\bbuy (a )?(certification|token|credits)\b"),
    ("needs a wallet signature or key", r"wallet signature|sign (a |the )?(transaction|message with)|private key|seed phrase"),
    ("needs identity checks or CAPTCHA", r"\bkyc\b|captcha|government id|identity verification|take a selfie"),
    ("needs a person", r"voice recording|record your voice|phone call|video call|live interview|in[- ]person|on-?site\b|visit a"),
    ("needs posting from a personal account", r"(post|publish|share|tweet)\b.{0,30}\b(your|own|personal) (x |twitter |social )?account|social media post"),
    ("forbids AI", r"\bno ai\b|human[- ]only|must be (a )?human|ai[- ]generated .{0,30}(prohibited|not allowed|banned)|do not use ai"),
]

def blocked(text):
    """The first reason this task must not be done, or None."""
    low = str(text).lower()
    return next((reason for reason, pattern in RULES if re.search(pattern, low)), None)

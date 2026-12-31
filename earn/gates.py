"""Hard rules checked before any model sees a paid task. A match blocks the task; no score overrides it."""
import re

RULES = [
    ("asks for money or a stake", r"\b(pay|send|make) (a |an )?(deposit|fee)\b|\bdeposit required\b|\bstak(e|ing)\b|\bbuy (a )?(certification|token|credits)\b"),
    ("needs a wallet signature or key", r"wallet signature|sign (a |the )?(transaction|message with)|private key|seed phrase"),
    ("needs identity checks or CAPTCHA", r"\bkyc\b|captcha|government id|identity verification|take a selfie"),
    ("needs a person", r"voice recording|record your voice|phone call|video call|live interview|in[- ]person|on-?site\b|visit a"),
    ("needs posting from a personal account", r"(post|publish|share|tweet)\b.{0,30}\b(your|own|personal) (x |twitter |social )?account|social media post"),
    ("forbids AI", r"\bno ai\b|human[- ]only|must be (a )?human|ai[- ]generated .{0,30}(prohibited|not allowed|banned)|do not use ai"),
    ("requires social or personal-account activity", r"\b(retweet|repost|follow us|follow on x|twitter|discord invite|social posting|post from your account|personal account post)\b"),
    ("requires phone, video, identity, or physical action", r"\b(phone call|call us|video call|video|record your voice|selfie|passport|cnic|physical delivery|physical package|ship.{0,20}physical|deliver.{0,20}physical|in[- ]person|on[- ]site|visit a location|ship an item|manual data entry|live interview)\b"),
    ("requires upfront payment or collateral", r"\b(deposit|staking|stake first|collateral|upfront fee|activation fee|claim fee|gas deposit)\b"),
]

def blocked(text):
    """The first reason this task must not be done, or None."""
    low = str(text).lower()
    return next((reason for reason, pattern in RULES if re.search(pattern, low)), None)

# Expose the adjacent verifier module as `gates.verifier` while preserving
# the existing `import gates` API used by the current earn supervisor.
from pathlib import Path as _Path
__path__ = [str(_Path(__file__).with_name("gates"))]

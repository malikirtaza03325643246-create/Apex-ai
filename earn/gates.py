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


ALTERNATIVES = [
    (r"\b(no ai|human[- ]only|must be (a )?human|do not use ai)\b",
     "Do not submit AI-generated work. Find a separate AI-permitted listing or offer a clearly disclosed human-reviewed service."),
    (r"\b(wallet signature|sign (a |the )?transaction|private key|seed phrase)\b",
     "Do not sign or handle keys. Offer an off-chain code review, threat model, or test plan instead."),
    (r"\b(kyc|captcha|government id|identity verification|selfie)\b",
     "Do not bypass identity checks. Use a platform that lawfully supports the worker's existing verified account."),
    (r"\b(phone call|video call|record your voice|in[- ]person|on[- ]site|visit a location)\b",
     "Do not fake human presence. Look for text-only remote work or prepare a script/sample for a separate eligible task."),
    (r"\b(deposit|staking|stake first|collateral|upfront fee|activation fee|claim fee|gas deposit)\b",
     "Skip any pay-to-work task. Search for zero-deposit, escrow-funded work with no wallet spend."),
    (r"\b(retweet|repost|follow us|follow on x|twitter|discord invite|social posting|personal account post)\b",
     "Do not use or impersonate a personal account. Offer platform-compliant copywriting or community documentation instead."),
]

def safe_alternative(text):
    """Suggest a lawful alternative to a blocked task; never overrides the hard gate."""
    low = str(text).lower()
    for pattern, suggestion in ALTERNATIVES:
        if re.search(pattern, low):
            return suggestion
    return "Do not bypass the restriction. Search another listing or deliver an allowed, independently scoped service."

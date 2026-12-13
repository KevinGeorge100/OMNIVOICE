"""Deterministic urgent-situation redirect for clinic tenants (OV-078).

This is a safety net, not triage: it never judges severity or gives medical advice. If a caller's
words match a conservative list of urgent phrases, the server speaks a fixed redirect to emergency
services instead of continuing a booking. A false positive only delays a booking; a miss is the
risk, so the list errs towards matching. It does not replace clinical or legal review.
"""
from __future__ import annotations

import re

URGENT_PATTERNS = tuple(re.compile(pattern) for pattern in (
    r"\bchest (pain|tightness|pressure)\b",
    r"\bheart attack\b",
    r"\b(can ?not|can'?t|cannot|unable to|trouble|difficulty) breath",
    r"\b(not|stopped|stops) breathing\b",
    r"\bshort(ness)? of breath\b",
    r"\bunconscious\b|\bunresponsive\b|\bpassed out\b|\bfainted\b",
    r"\b(severe|heavy|heavily|a lot of|lots of) bleeding\b|\bbleeding (heavily|badly|a lot|a lot)\b|\bwon'?t stop bleeding\b",
    r"\bstroke\b",
    r"\bseizure\b|\bconvuls",
    r"\bchoking\b",
    r"\boverdose\b|\bpoison",
    r"\b(suicid|kill myself|end my life|want to die)",
    r"\bemergency\b|\bambulance\b",
    r"\b(severe|terrible|unbearable) pain\b",
))

URGENT_REPLY = (
    "This sounds urgent. Please call emergency services on 112 or go to the nearest emergency "
    "department right now. I cannot give medical advice. If you are not in immediate danger, "
    "tell me and I will help with an appointment."
)


def is_urgent(text: str) -> bool:
    lowered = " ".join((text or "").casefold().replace("’", "'").split())
    return any(pattern.search(lowered) for pattern in URGENT_PATTERNS)

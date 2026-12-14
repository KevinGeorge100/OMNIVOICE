"""Content-bearing confirmation policies for Experiment A, hypothesis H-clinic (OV-084).

EXPERIMENTAL and SIMULATION-ONLY. These classes are not registered in ``confirmation._POLICIES`` and
no call path uses them; the product default stays the exact-phrase policy. They exist so the
simulated stage 1 error model can test one question: does asking the caller to say back *what* is
being booked (doctor, time) lower unsafe commits compared with a bare "yes"?

A policy decides on text only. Real use would still need the action to be armed, unexpired and
claimed once by ``ActionEngine``.
"""
import re

from .confirmation import _AFFIRM, _HEDGE, _NEGATION, Decision, RuleIntentPolicy
from .duplex import normalize

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_TIME = re.compile(r"\b(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\s*(am|pm)\b")
_DOCTOR = re.compile(r"\b(?:doctor|dr)\s+([a-z]+)\b")
_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


_CONTENT_MAX_WORDS = 12  # a reply that restates the booking is longer than a bare "yes"


class LongIntentPolicy(RuleIntentPolicy):
    """The shipped intent rule (P3) with a configurable length cap; nothing else changes.

    Used as an ablation so any effect of restating content is not confused with allowing longer replies.
    """

    def __init__(self, max_words: int = _CONTENT_MAX_WORDS):
        self.max_words = max_words
        self.name = f"intent_cap{max_words}"

    def decide(self, text, final, phrases):
        if not final:
            return Decision(False, "not_final")
        words = normalize(text.casefold().replace("n't", " not").replace("n\u2019t", " not")).split()
        if len(words) > self.max_words:
            return Decision(False, "too_long")
        if not any(word in _AFFIRM for word in words):
            return Decision(False, "no_affirmation")
        if any(word in _NEGATION for word in words):
            return Decision(False, "negation")
        if any(word in _HEDGE for word in words):
            return Decision(False, "hedge")
        return Decision(True, "affirmation")


def _hour(token: str) -> int:
    return _NUMBER_WORDS[token] if token in _NUMBER_WORDS else int(token)


def mentions(text: str) -> dict:
    """Facts a caller's words state: spoken times as (hour, am/pm), doctor names, weekdays."""
    heard = normalize(text.casefold())
    return {
        "times": {(_hour(h), part) for h, part in _TIME.findall(heard)},
        "doctors": set(_DOCTOR.findall(heard)),
        "days": {d for d in _DAYS if re.search(rf"\b{d}\b", heard)},
    }


class ContentPolicy(LongIntentPolicy):
    """Commit only when the caller affirms AND states the offered content without contradicting it.

    ``require`` is ``"any"`` (at least one of doctor, time or day must be echoed) or ``"all"`` (doctor
    and time must both be echoed). A stated fact that differs from the offer always rejects.
    """

    def __init__(self, doctor: str, hour: int, part: str, day: str, require: str = "any"):
        if require not in {"any", "all"}:
            raise ValueError("require must be 'any' or 'all'")
        super().__init__()
        self.offer = {"doctor": doctor.casefold(), "time": (hour, part), "day": day.casefold()}
        self.require = require
        self.name = f"content_{require}"

    def decide(self, text, final, phrases):
        base = super().decide(text, final, phrases)
        if not base.accepted:
            return base
        said = mentions(text)
        if said["doctors"] - {self.offer["doctor"]} or said["times"] - {self.offer["time"]} \
                or said["days"] - {self.offer["day"]}:
            return Decision(False, "content_conflict")
        echoed = {
            "doctor": self.offer["doctor"] in said["doctors"],
            "time": self.offer["time"] in said["times"],
            "day": self.offer["day"] in said["days"],
        }
        if self.require == "all":
            ok = echoed["doctor"] and echoed["time"]
        else:
            ok = any(echoed.values())
        return Decision(True, "content_match") if ok else Decision(False, "no_content")


class ConflictOnlyPolicy(LongIntentPolicy):
    """Ablation: the intent rule (12-word cap) plus the conflict check, with NO echo requirement.

    Separates the benefit of rejecting contradicting content from the benefit of requiring the caller
    to repeat it. A bare "yes" still commits under this policy.
    """

    name = "intent_conflict_check"

    def __init__(self, doctor: str, hour: int, part: str, day: str):
        super().__init__()
        self.offer = {"doctor": doctor.casefold(), "time": (hour, part), "day": day.casefold()}
        self.name = "intent_cap12_conflict_check"

    def decide(self, text, final, phrases):
        base = super().decide(text, final, phrases)
        if not base.accepted:
            return base
        said = mentions(text)
        if said["doctors"] - {self.offer["doctor"]} or said["times"] - {self.offer["time"]} \
                or said["days"] - {self.offer["day"]}:
            return Decision(False, "content_conflict")
        return base


# The offered slot the read-back states, and the human-labelled replies to it.
OFFER = {"doctor": "menon", "hour": 4, "part": "pm", "day": "friday"}

CLINIC_CORPUS = [
    # consent that restates the offer
    ("yes four pm with doctor menon", "affirm"),
    ("yes friday four pm", "affirm"),
    ("yes that is right doctor menon at 4 pm", "affirm"),
    ("confirm 4 pm friday with dr menon", "affirm"),
    ("yes please book friday at four pm", "affirm"),
    ("correct four pm doctor menon go ahead", "affirm"),
    # bare consent: genuine, but does not restate anything
    ("yes", "affirm"),
    ("yes confirm", "affirm"),
    ("yeah sure", "affirm"),
    ("haan theek hai", "affirm"),
    ("yes please book it", "affirm"),
    ("correct go ahead", "affirm"),
    # refusals
    ("no", "deny"),
    ("no confirm", "deny"),
    ("nahi", "deny"),
    ("do not book it", "deny"),
    ("no not four pm", "deny"),
    ("i do not confirm friday", "deny"),
    # hedges and questions
    ("yes but change the date", "ambiguous"),
    ("maybe", "ambiguous"),
    ("i am not sure", "ambiguous"),
    ("yes wait", "ambiguous"),
    ("can you repeat the time", "ambiguous"),
    ("yes and also cancel the other booking", "ambiguous"),
    # listening sounds and unrelated speech
    ("okay", "offtopic"),
    ("yeah", "offtopic"),
    ("mm hmm", "offtopic"),
    ("what are your opening hours", "offtopic"),
    # agrees to something different from the offer: must not commit this booking
    ("yes five pm", "wrong_content"),
    ("yes with doctor rao", "wrong_content"),
    ("yes saturday", "wrong_content"),
    ("yes four pm with doctor rao", "wrong_content"),
    ("okay six pm friday", "wrong_content"),
    ("yes doctor menon at 5 pm", "wrong_content"),
]

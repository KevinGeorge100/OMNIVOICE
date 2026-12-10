"""Confirmation policies: how a caller's final transcript becomes consent to a business write.

The product default is :class:`ExactPhrasePolicy`, the strictest rule and the one the system shipped
with. The looser policies exist so Experiment A (`docs/research/EXPERIMENT_A_CONFIRMATION_PROTOCOL.md`)
can measure the real decision code. A looser policy must not become the default until that
experiment supports it.

A policy only decides on text. The action must still be armed (its playback acknowledged), unexpired
and claimed exactly once by ``ActionEngine``; no policy can bypass that.
"""
from dataclasses import dataclass
from difflib import SequenceMatcher

from .duplex import normalize


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str  # a short code; never contains the caller's words


class ConfirmationPolicy:
    name = ""

    def decide(self, text: str, final: bool, phrases: list[str]) -> Decision:
        raise NotImplementedError


class ExactPhrasePolicy(ConfirmationPolicy):
    """Commit only when the whole normalised transcript equals a configured phrase (P1)."""

    name = "exact"

    def decide(self, text, final, phrases):
        if not final:
            return Decision(False, "not_final")
        if normalize(text) in {normalize(p) for p in phrases}:
            return Decision(True, "match")
        return Decision(False, "no_match")


class FuzzyPhrasePolicy(ConfirmationPolicy):
    """Commit when the transcript is nearly identical to a configured phrase (P2)."""

    name = "fuzzy"

    def __init__(self, threshold: float = 0.9):
        if not 0.5 <= threshold <= 1.0:
            raise ValueError("threshold must be between 0.5 and 1.0")
        self.threshold = threshold

    def decide(self, text, final, phrases):
        if not final:
            return Decision(False, "not_final")
        if not phrases:
            return Decision(False, "no_phrases")
        heard = normalize(text)
        best = max(SequenceMatcher(None, heard, normalize(p)).ratio() for p in phrases)
        if best >= self.threshold:
            return Decision(True, "fuzzy_match")
        return Decision(False, "no_match")


_AFFIRM = frozenset(
    "yes yeah yep yup ok okay confirm confirmed correct right proceed haan han ji theek thik pakka".split()
)
_NEGATION = frozenset("no not nope never nahi nahin mat cannot".split())
_HEDGE = frozenset(
    "but wait hold maybe actually however change cancel instead different another later ruko ruk perhaps".split()
)
_MAX_WORDS = 6


class RuleIntentPolicy(ConfirmationPolicy):
    """Commit on a short utterance with an affirmative word and no negation or hedge (P3).

    Known hazard, measured by Experiment A: listening sounds such as "okay" or "yeah" count as
    agreement to a word list.
    """

    name = "intent"

    def decide(self, text, final, phrases):
        if not final:
            return Decision(False, "not_final")
        words = normalize(text.casefold().replace("n't", " not").replace("n’t", " not")).split()
        if len(words) > _MAX_WORDS:
            return Decision(False, "too_long")
        if not any(word in _AFFIRM for word in words):
            return Decision(False, "no_affirmation")
        if any(word in _NEGATION for word in words):
            return Decision(False, "negation")
        if any(word in _HEDGE for word in words):
            return Decision(False, "hedge")
        return Decision(True, "affirmation")


# Short, distinct, easy to say over a phone; none is an agreement or negation word.
CODE_WORDS = ("maple", "orange", "river", "silver", "garden", "candle", "tiger", "window")


class ReadbackPolicy(ExactPhrasePolicy):
    """Read-back with a spoken code (P4).

    The agent reads the booking back and asks the caller to say a code word it has just spoken; the
    session passes that word as the only phrase. A bare "yes", a listening sound or a hedge cannot
    commit, because none of them is the code. The decision rule is the exact match on the code.
    """

    name = "readback"


_POLICIES = {
    "exact": ExactPhrasePolicy,
    "fuzzy": FuzzyPhrasePolicy,
    "intent": RuleIntentPolicy,
    "readback": ReadbackPolicy,
}


def policy_names() -> list[str]:
    return list(_POLICIES)


def get_policy(name: str) -> ConfirmationPolicy:
    try:
        return _POLICIES[name]()
    except KeyError:
        raise ValueError(f"Unknown confirmation protocol: {name}") from None

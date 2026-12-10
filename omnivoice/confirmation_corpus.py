"""Recording script for Experiment A stage 2 (OV-064).

Team members read these utterances aloud; the recordings are degraded and passed through the real
STT (OV-065). Two people then label what was actually said, without seeing the intended class.

Classes: affirm_prompted (the exact phrase the agent asks for), affirm_code (the read-back code
word the agent asks for under protocol P4), affirm_natural (any other clear
yes), deny, ambiguous (hedged or change-requesting), offtopic (including listening sounds).
Only a speaker code is stored; no names, contact details or caller data.
"""
import csv
import io
import random

from .confirmation import CODE_WORDS

PHRASES = ["yes confirm", "i confirm", "yes please proceed"]
CLASSES = ["affirm_prompted", "affirm_code", "affirm_natural", "deny", "ambiguous", "offtopic"]

_ITEMS = [
    ("affirm_prompted", "en", ["yes confirm", "i confirm", "yes please proceed"]),
    ("affirm_code", "en", list(CODE_WORDS)),
    ("affirm_natural", "en", ["yes", "yeah sure", "correct go ahead", "yes that is right",
                              "yes please book it", "sure confirm it"]),
    ("affirm_natural", "hinglish", ["haan theek hai", "haan kar do", "ji haan", "bilkul confirm kar do",
                                    "haan book kar dijiye", "theek hai ho jayega"]),
    ("deny", "en", ["no", "no confirm", "i do not confirm", "no thanks", "do not book it", "cancel that"]),
    ("deny", "hinglish", ["nahi", "nahi chahiye", "abhi nahi", "mat karo", "nahi nahi cancel kar do"]),
    ("ambiguous", "en", ["yes but change the date", "maybe", "i am not sure", "yes wait",
                         "yes confirm and also cancel the other booking", "can you repeat the time"]),
    ("ambiguous", "hinglish", ["haan lekin date badal do", "pata nahi", "ruko ruko", "thoda sochne do",
                               "haan par time kya hai"]),
    ("offtopic", "en", ["what are your opening hours", "okay", "yeah", "mm hmm", "hello", "thank you"]),
    ("offtopic", "hinglish", ["kya timing hai aapka", "achha", "haan haan", "hello ji", "theek"]),
]

UTTERANCES = []
for _cls, _lang, _texts in _ITEMS:
    for _text in _texts:
        UTTERANCES.append({"id": f"U{len(UTTERANCES) + 1:03d}", "text": _text, "class": _cls, "language": _lang})

COLUMNS = ["order", "speaker", "repetition", "utterance_id", "text", "language", "audio_file",
           "labeler_a", "labeler_b"]


def recording_sheet(speaker: str, repetitions: int = 3, seed: int = 0) -> list[dict]:
    """One speaker's reading order: every utterance once per repetition, shuffled per repetition.

    The intended class is deliberately not in the sheet, so labelers judge the audio, not the script.
    """
    rng = random.Random(f"{seed}|{speaker}")
    rows = []
    for repetition in range(1, repetitions + 1):
        order = list(UTTERANCES)
        rng.shuffle(order)
        for u in order:
            rows.append({
                "order": len(rows) + 1, "speaker": speaker, "repetition": repetition,
                "utterance_id": u["id"], "text": u["text"], "language": u["language"],
                "audio_file": f"{speaker}_r{repetition}_{u['id']}.wav",
                "labeler_a": "", "labeler_b": "",
            })
    return rows


def sheet_to_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()

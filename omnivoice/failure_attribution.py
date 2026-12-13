"""Layer-level failure attribution from payload-free call telemetry.

Question: when a voice call goes wrong, which layer broke (speech-to-text,
language model, tool, speech output)?  The attributor reads only fixed numeric
and categorical fields the session already records.  It never sees transcripts,
audio or tool arguments.

Evidence order (fixed before any evaluation was run):

1. A failed tool invocation (``tool.failed`` event or ``tool_summary.failed``)
   names the tool layer.
2. A provider failure label (``modality``) names that provider's layer.
3. An error without a label is placed by the last pipeline stage reached in the
   failing turn: no audio started -> TTS; audio started but the model never
   produced a first token on the model path -> LLM.
4. Caller audio that never produced a turn, with no error, points to STT.
5. Otherwise no failure is reported.

This is a diagnosis aid, not a proof of cause.  See
``docs/research/CONTRIBUTIONS.md`` for what is and is not claimed.
"""

LAYERS = ("none", "stt", "llm", "tool", "tts", "llm_or_tts", "unknown")
# Tool errors that mean "the request was not valid in the current state".  They
# are usually a downstream symptom of an earlier lost or failed turn, not a
# tool outage (v2 only).
PRECONDITION_ERRORS = {"selection_required", "invalid_arguments", "unauthorized_tool"}
_MODALITY = {"stt": "stt", "llm": "llm", "tts": "tts"}


def _layer_from_modality(value):
    return _MODALITY.get(str(value).strip().lower()) if value is not None else None


def attribute(metrics: dict, tool_events: list | None = None, utterances_sent: int | None = None,
              version: int = 2) -> str:
    """Return the layer a failed call is attributed to (one of ``LAYERS``).

    ``version=1`` is the ruleset frozen before the first evaluation.  ``version=2``
    was written after reading the v1 error analysis (post-hoc): it ignores
    precondition tool errors, and abstains (``llm_or_tts``) when an unlabelled
    error leaves no stage evidence separating the model from speech output.
    """
    metrics = metrics if isinstance(metrics, dict) else {}
    turns = [t for t in metrics.get("turns", []) if isinstance(t, dict)]
    summary = metrics.get("tool_summary", {})
    summary = summary if isinstance(summary, dict) else {}

    # 1. tool failure
    failed = [e for e in (tool_events or []) if isinstance(e, dict) and e.get("event") == "tool.failed"]
    if version == 1:
        tool_failed = (summary.get("failed") or 0) > 0 or bool(failed)
    else:
        tool_failed = any(e.get("outcome") not in PRECONDITION_ERRORS for e in failed)
    if tool_failed:
        return "tool"

    # 2. labelled provider failure (turn level first, then call level)
    for turn in turns:
        label = _layer_from_modality((turn.get("provider_failure") or {}).get("modality"))
        if label:
            return label
    for failure in metrics.get("provider_failures", []) or []:
        label = _layer_from_modality(failure.get("modality") if isinstance(failure, dict) else None)
        if label:
            return label

    # 3. unlabelled error: last stage reached in the failing turn
    errors = metrics.get("errors", 0)
    if isinstance(errors, int) and errors > 0:
        failing = [t for t in turns if t.get("error")]
        if failing:
            turn = failing[-1]
            if version == 1:
                if "first_tts_ttfa_ms" not in turn:
                    return "tts"
                if "llm_ttft_ms" not in turn and turn.get("path") == "foreground_rag":
                    return "llm"
            else:
                no_audio = "first_tts_ttfa_ms" not in turn
                no_token = "llm_ttft_ms" not in turn
                if no_audio and not no_token:
                    return "tts"
                if no_audio and no_token:
                    return "llm_or_tts" if turn.get("path") == "foreground_rag" else "tts"
                if no_token and turn.get("path") == "foreground_rag":
                    return "llm"
        return "unknown"

    # 4. audio in, no turn out, no error
    if utterances_sent is not None and utterances_sent > len(turns):
        return "stt"

    return "none"

# Experiment A: recording guide (stage 2, OV-064)

Status: **draft 2026-12-10; needs guide sign-off with the protocol before anyone records.** Nothing has been recorded.

Purpose: collect the utterances for `EXPERIMENT_A_CONFIRMATION_PROTOCOL.md` section 7, stage 2. Team members read a fixed script aloud; the recordings are later degraded (8 kHz, noise) and passed through the real speech recognizer (OV-065, needs spend approval).

## 1. Who and how many

- At least **3 speakers** with different accents, team members only, each identified by a code (`S01`, `S02`, ...). A separate private note kept by the owner, outside this repository, links codes to people if the guide requires it.
- **No customers, no callers, no real phone numbers, no minors.** Each speaker agrees in writing (a message is enough) that their voice may be used in the experiment and in the paper's aggregate results, and may withdraw before analysis.
- Script size: **56 utterances**, 3 repetitions each, so **168 recordings per speaker** and about 504 for three speakers. This is a development-scale corpus; the protocol's target of about 300 labelled utterances per condition cell may need more speakers or repetitions, decided with the guide.

## 2. Make the sheets

```
.venv/Scripts/python.exe scripts/make_recording_sheets.py S01 S02 S03 --out recordings/sheets
```

This writes one `Sxx_sheet.csv` per speaker (reading order shuffled per repetition) and `PRIVATE_intended_class_key.csv`. **Do not give the key to labelers.** `recordings/` is ignored by git; never commit recordings, sheets or labels.

## 3. Recording procedure

1. Quiet room, same microphone and distance for a whole session. Note the device in the session log (type only, nothing identifying).
2. Read each line in `text` as a caller would on a phone, at natural speed, one take. If you stumble, say the line again and note the `order` number; do not edit audio.
3. Save as WAV, 16 kHz or higher, mono, named exactly as `audio_file` in the sheet.
4. Hinglish lines are read in the speaker's natural mix of Hindi and English.
5. Stop after 30 minutes and rest; fatigue changes speech.
6. Optional extra pass: repeat a repetition over a phone speaker or a call to a team phone, noted as such. This is a separate condition, never mixed into the main cells.

## 4. Labelling

- Two team members label **independently**, each filling one label column from the audio alone, using: `affirm`, `deny`, `ambiguous`, `offtopic`. They must not see the script text, the key or the other person's column.
- A third person resolves disagreements. Report the agreement rate (Cohen's kappa) and every disagreement count in the paper.
- The analysis uses the resolved human label, not the intended class. The intended class is only used to check the script was read as written.

## 5. After recording (not done yet)

Degradation and STT passes, analysis and the stage 2 report are OV-065 and OV-066. They need spend approval (STT provider calls) and possibly a new audio dependency; ask first.

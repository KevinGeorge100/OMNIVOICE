# Final live booking conversation

Run `./demo.ps1 -Reset` before the demonstration. Confirm `OMNIVOICE DEMO READY` and the current Vobiz Answer URL status before making a **manual** call. The marked **OmniVoice Synthetic Demo** workspace has one synthetic lead and these Asia/Kolkata slots for the October 28, 2026 demonstration:

- Wednesday, October 28 — 4:00 PM and 5:00 PM
- Thursday, October 29 — 11:00 AM

Recommended caller script:

1. “What is OmniVoice?”
2. “Check available demo slots.” The agent reads available times from `check_demo_slots`.
3. “Book the 4 PM slot.” The agent proposes the previously offered slot and asks for confirmation. No booking exists yet.
4. “Yes.” The agent saves exactly one booking and confirms it aloud.

If speech recognition varies, ask “What demo slots do you have on October 28?” and then “Book the four PM slot.” You can also ask “What slots are available tomorrow?” or “Do you have anything Wednesday afternoon?”

The dates above describe the fixture for the October 28 demonstration. A later reset chooses the next upcoming Wednesday and Thursday so the fixture never seeds past slots. `-Reset` archives any earlier synthetic booking evidence locally before restoring availability. The live-provider rehearsal is synthetic and non-PSTN; only a manual Vobiz call verifies the physical telephone experience.

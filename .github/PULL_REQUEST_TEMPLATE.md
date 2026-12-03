## What changes

Describe the concrete behavior or documentation outcome and link the relevant `OV-` backlog item.

## Size and verification
- Backlog item (`OV-XXX`) and one-sentence reason this is a single logical change:
- How a reviewer can verify it (commands or steps):
- Rollout: flag name or "none"; kill-switch if live behaviour changes:

## Evidence

- Checks run (pytest, Ruff, browser E2E, release gate, link/diagram review as applicable):
- For performance or telephony claims, identify the measurement boundary: synthetic/local, live gateway, live PSTN, or physical acoustic.
- Remaining limitations or provider dependencies:

## Safety and scope

- [ ] No secrets, real call data, private stream URLs, or internal review material are included.
- [ ] Carrier media, interruption, tenant isolation, and confirmation-gated writes remain intact, or changes are explicitly tested.
- [ ] Targets and planned capabilities are not presented as measured or deployed facts.

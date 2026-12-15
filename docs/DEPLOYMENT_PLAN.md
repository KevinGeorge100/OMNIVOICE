# Deployment plan: a permanent, always-on OmniVoice (OV-039)

**Status:** Plan only (2026-12-15). Nothing is deployed and nothing has been bought. It builds on `docs/DEPLOYMENT.md` (the how-to) and `docs/research/OV-032_CLOUD_DEPLOYMENT.md` (the evidence record). Prices are **UNKNOWN** here: check each provider's own pricing page on the day you decide, and do not rely on a number written in a document.

## 1. Why this is needed
The console is reachable today only through a temporary Cloudflare quick tunnel to the owner's PC. It dies when the PC sleeps, the address changes on every restart, and it runs the owner's machine. The landing page is separate and already permanent (Vercel). A client (a hospital) can only be shown, or trust, a stable HTTPS address that stays up.

## 2. What must be true after deployment
- A fixed HTTPS address serves the console, the API and the live-events stream.
- One worker, one durable volume (SQLite needs both; see `DEPLOYMENT.md` section 1).
- Secrets live only in the host's secret store, never in git, chat or logs.
- The first account is created on the public address using the platform administrator token (owner types it; we never see it).
- A hospital joins by invite link (OV-088) and works through the setup checklist (OV-089).
- Backups exist and a rollback has been rehearsed once.

## 3. Options (owner decides)
| Option | Fits because | Watch out for | Cost |
| --- | --- | --- | --- |
| **Railway** (owner's earlier choice) | Dockerfile deploy from GitHub, volume, automatic TLS | Needs a paid plan (the blocker since 2026-10); nearest region listed is Singapore | UNKNOWN, verify |
| **Fly.io, Mumbai** | Region close to Indian carriers; volume; native WebSocket | CLI-driven; volume is tied to one machine | UNKNOWN, verify |
| **Small VPS, Bangalore** (Docker Compose + Caddy) | Full control, `compose.yaml` already exists | We own patching, firewall and restarts | UNKNOWN, verify |
| Stopgap: named Cloudflare tunnel | Stable address, no new host | Still needs the PC on; needs a domain name | UNKNOWN, verify |

Recommendation: keep the Railway choice if a paid plan is acceptable, because the repo is already prepared for it (`PORT` handling, one worker, `tests/test_deployment.py`). Fly Mumbai is the fallback if latency to Indian carriers matters later. The PC-bound stopgap is not a deployment.

## 4. Work plan (small, independently verifiable steps)
| # | Step | Who | Done when |
| --- | --- | --- | --- |
| D0 | Choose provider, region and monthly budget; approve spend | **Owner** | Decision recorded in this file |
| D1 | Create the project and a persistent volume at `/app/data`; connect the GitHub repo | Owner (account) / Claude (instructions) | Build starts from `main` |
| D2 | Set secrets in the host dashboard: `OMNI_ADMIN_TOKEN` (long, random), `OMNI_PUBLIC_BASE_URL`; leave `OMNI_ENABLE_OUTBOUND=false`; provider keys only if live voice is wanted | **Owner** | Variables set; none pasted into chat |
| D3 | First deploy; check `/healthz`, `/readyz`, then `GET /api/auth/status` shows `setup_required: true` | Claude reads, owner approves | Both endpoints answer 200 on the public address |
| D4 | Create the platform owner account on the public page (owner types the token and password) | **Owner** | Sign-in works; setup closed |
| D5 | Create a synthetic clinic client, make an owner invite, join it in a private window, walk the checklist | Claude + owner | Same journey as `tests/browser_invite_check.py` and `tests/browser_wizard_check.py`, by hand |
| D6 | Point the browser checks at the deployed address (read-only parts) and record counts | Claude | Output quoted in the evidence record |
| D7 | Backup and rollback: scheduled snapshot of the volume plus a `sqlite3 .backup` copy; redeploy the previous image once | Claude drafts, owner approves | A restore is shown to work on a copy |
| D8 | Update `DEPLOYMENT.md`, `PROJECT_STATUS.md`, `BACKLOG.md` (OV-039) and the Review 1 deck's "not done" list | Claude | Docs match reality |

D3 to D6 are what turns "deployed" into a claim we can make. Until D6 is quoted, say "deployment prepared", not "deployed".

## 5. Evidence class and honest limits
A deployed instance serving synthetic data is **live gateway, synthetic**. It is **not** a real phone line and says nothing about call quality or latency. A real inbound call needs a connected carrier number (Vobiz, owner decision 2026-12-03), carrier credit and a spend approval; that is a separate step (OV-039 follow-on) and stays unclaimed until done.

## 6. Risks and open questions
- **Real patient data.** Do not put real caller or patient data on the deployment until retention, access and consent have been decided with the clinic. Legal requirements under Indian data-protection law are **UNKNOWN to this project**; get a qualified opinion before any pilot.
- **Single worker, single volume.** One instance means no zero-downtime deploy and no scaling. Acceptable for the college demos and a first pilot; recorded in `DEPLOYMENT.md`.
- **Admin token handling.** Treat as a password: random, 48+ characters, set only in the host dashboard, rotated if ever exposed.
- **Public sign-up surface.** Invite and sign-in endpoints are rate limited (OV-088); the host's own firewall and TLS are the other layer.
- **Cost surprises.** Set a spending cap or alert in the host before the first deploy.
- **Time.** Review 1 is 16-17 December. A first deployment is not required for it; the tunnel plus the recorded evidence is enough. Target D0 to D6 before Review 2 (11-22 January), with the real-call test only after a spend approval.

## 7. Decisions needed from the owner
1. Provider and region (recommended: Railway, or Fly Mumbai).
2. Monthly budget and a cap.
3. Do we want a custom domain name (adds cost) or the host's free address?
4. Who holds the administrator token (recommended: only the owner, in a password manager).

# OV-087: Onboarding plan (CLIENT and client-staff flows)

Status: **Planned** (owner approved planning 2026-12-15; nothing built yet).
Process: `docs/process/ENGINEERING_PROCESS.md`. Owner approval is needed for each commit, push and merge.

## 1. Terms (owner convention, 2026-12-15)
| Term | Meaning | Code name |
|---|---|---|
| Platform admin | Person who runs the OmniVoice server; holds the administrator token | `admin_token` |
| CLIENT | The business or clinic that uses OmniVoice to run its calls | `tenant` (do not rename) |
| Client staff | A CLIENT's people who sign in to the console | `users`, roles owner / admin / operator / read-only |
| USER | The person who phones the CLIENT's number | caller |

Customer-facing text uses CLIENT and USER. The paper keeps "caller". The console currently says "enterprise" in places (for example "New enterprise", "Select an enterprise"); the wording audit below replaces it with "client" where it is customer-facing.

## 2. What exists today (verified in code, 2026-12-15)
- `GET /api/auth/status` returns `setup_required` when the `users` table is empty.
- `POST /api/auth/setup` creates the first **owner**. It is gated: the administrator token, or a loopback client when no token is configured. This is deliberate, so a fresh install cannot be claimed by whoever finds it first. It is rate limited and race-safe (atomic insert).
- `POST /api/auth/login`, `/logout`, `/password` (self-service change, other sessions revoked).
- `POST /api/users` (owner only): creates client staff **with a password the owner chooses**; roles owner, admin, operator, read-only; operators and read-only members are tied to at least one tenant. Audited.
- Console can create a client (enterprise) with a business type (OV-080), doctors and slots, FAQs, phone lines.

## 3. Gaps
1. The first-run screen is titled "Create your operator account" and asks for the administrator token with no explanation. A platform admin sees it once; anyone else is confused.
2. One shared form mixes first-run setup, sign-in and token connect.
3. No guided path from "empty install" to "a client that can take a test call". The pieces exist but are not joined.
4. Staff are given a password by the owner; there is no invite link, email verification or reset by email (these need outbound email, which does not exist).
5. Customer-facing wording says "enterprise".
6. No public self-serve sign-up. This is out of scope until deployment (section 6).

## 4. Slices (MoSCoW, smallest verifiable first)
**S1. Guided first-run (Must).** The setup screen says plainly who it is for ("Platform admin setup, done once on the server"), explains the token, offers the local-only route, and links to sign-in. No change to the setup security rules. After setup the owner lands on S2.
*Acceptance:* a fresh database shows the new setup page; the token is still required over the network; existing setup tests unchanged and passing; browser check covers the page.

**S2. Sign-in page (Must).** A separate, plain email-and-password sign-in with "remember me". Administrator-token connect moves under "Platform admin" so client staff never meet it.
*Acceptance:* sign-in, logout and password change flows unchanged in API terms; no secret is shown or logged; light theme default; works at phone width.

**S3. Client setup wizard (Must for Review 2, thin version for Review 1 if time allows).** Steps: (1) client name and business type; (2) doctors and slots for a clinic, or services for others; (3) approved FAQs, with the seven synthetic clinic FAQs from `PRODUCT_NICHE_CLINIC.md` Appendix A offered as editable suggestions; (4) phone line (skippable in demo); (5) test call and a readiness checklist. Progress is **derived from existing data** (tenant, doctors, slots, FAQs, line), so it is resumable and needs **no schema change**.
*Acceptance:* a new owner reaches a ready client without leaving the wizard; each step reuses existing endpoints; skipping and returning works; tests for each step; browser check walks the whole path on a temporary database.

**S4. Wording audit (Should).** Replace customer-facing "enterprise" with "client", and "operator account" with role names; no change to code identifiers, API paths or database columns.
*Acceptance:* strings only; all 596 tests and the browser check still pass.

**S5. Staff onboarding (Should).** Clearer "Add staff" form (role explained in one line each), and a "change your password" prompt on first sign-in. A forced change needs a flag on the user row: that is a **schema change and needs owner approval**.

**S6. Won't now.** Public self-serve sign-up, email verification, reset by email, invite links, billing, SSO. Each needs email sending, abuse protection and a pricing decision, and the product is not deployed.

## 5. Sequencing against the college dates (dates fixed, scope flexible)
- **Before Review 1 (16 to 17 Dec):** S1, S2 and S4 only if each passes its checks. They are copy and layout changes with no backend rules touched. S3 is **not** promised for Review 1; if shown, call it a prototype.
- **Before Review 2 (11 to 22 Jan):** S3 complete, S5 if the owner approves the schema change.
- Re-prioritise after each slice; drop S4 or S5 before dropping S1 to S3.

## 6. Risks and rules
- Do not weaken the setup gate or any role check. Add a test that the setup still returns 403 without the token.
- Never print, log or store the administrator token; the wizard never asks for provider keys (they stay on the server).
- Do not break what works: run `scripts/verify-dod.ps1` (6 gates) before each commit.
- Evidence classes: onboarding is a product feature, not a research result; no claim about real clients or clinics.
- Public tunnels expose the sign-in page. Do not create accounts through a tunnel; create the first owner locally.

## 7. Decisions needed from the owner
1. Approve S1, S2, S4 for Review 1 and S3 for Review 2.
2. Is a forced password change on first sign-in wanted (needs a schema change)?
3. Should non-clinic clients (generic business) get the same wizard, or clinic only for now?
4. Is English the only onboarding language for now? (Assumed yes.)

## 8. Update 2026-12-15: client onboarding by invite (OV-088, owner-approved)
The owner pointed out that a hospital must never type the platform administrator token. Correct: the setup screen is a server bootstrap, not customer sign-up. Built:
- **Invite links.** The platform admin (or a client owner, for staff only) creates a one-time link for a client: `POST /api/tenants/{id}/invites`. The raw token is shown once and only its SHA-256 hash is stored (new additive `invites` table). Links expire after 7 days and work once; the claim is atomic (a raced link creates one account, proven by a mutation test). Lookup and accept are public but rate limited and answer invalid, used and expired links identically.
- **Client owner role.** Global role `client-owner`, tenant role `owner` (rank between operator and platform admin). It manages one client's FAQs, knowledge and staff invites. It cannot register tools, connect phone lines, place outbound calls, create clients, see other clients or use user admin; it cannot mint another owner.
- **Platform setup unaffected.** `setup_required` and the first-owner gate now count only platform accounts (owner, admin), so a hospital joining first cannot lock the platform out; the administrator token is still required for platform setup.
- **Nothing is emailed.** The link is shown once for the sender to pass on. Email delivery, reset links and public self-serve sign-up remain out of scope until deployment.
- **Console.** Fragment links (`/#invite=...`, never sent to a server) open a "Join <client>" page; an "Invite someone" button for platform admins and client owners.
Still open: client setup wizard (S3), staff list and removal for client owners, forced password change (schema), and owner-visible audit of invites for client owners.

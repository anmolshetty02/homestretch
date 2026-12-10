# Authentication, identity, access control, encryption, logging, audit

Conceptual design for a real deployment, plus an honest line on what the class prototype enforces in code today.
Builds on A3's data inventory and privacy analysis (`docs/rag-memory/compliance.md`: data types, sensitivity,
retention, HIPAA and FTC Health Breach Notification Rule), which this file does not repeat.

## Roles and permissions

| Role | Who | Can | Cannot |
|---|---|---|---|
| Patient (record owner) | Rosa, or her legal representative | Everything on her record; add or remove caregivers; export; delete | — |
| Primary caregiver | Maria (on the patient's `approved_caregivers` list) | Chat, bottle check, view and edit memory, see flags | Add caregivers; see other patients |
| Secondary caregiver | e.g. a sibling, added by the patient | Read plan, flags and answers; ask questions | Edit memory, run bottle checks, export |
| Clinician (hospital deployment only) | Care team under a BAA | Read open red flags and bottle-check results for their patients | Chat as the caregiver; read chat text unless the patient allows |
| Support staff | HomeStretch | Account and billing metadata | Any health data, unless the patient opens a time-limited, audited support grant |
| On-call engineer | HomeStretch | Logs and metrics, which hold no health data | Health records; production data access without a ticketed, audited break-glass |
| The model | DeepSeek via the orchestrator | Three read tools, scoped to the session's patient | Choose the patient; write memory; read photos by path; see other patients; see keys |

Rule of thumb: **identity and scope come from the session, never from text.** Nothing a caregiver types, and nothing
a tool returns, can change who the user is or whose record is open.

## Authentication and identity

- Sign-in: passkeys (WebAuthn) with an email magic link as fallback; caregivers enable a second factor because the
  record is health data. Hospital deployments sign in through the hospital's identity provider (OIDC/SAML).
- Linking a caregiver: the patient invites by email or phone and confirms in the app (A3 consent design); the
  invitation expires in 72 hours; removal takes effect on the caregiver's next request.
- Sessions: short-lived access token (15 minutes) + refresh token bound to the device; the server maps the token to
  (user, role, patient_id). The graph receives `patient` and `session_id` from that mapping only.
- Tool layer: the MCP server today is reachable on localhost only. Deployed remotely it would require OAuth 2.1
  bearer tokens (the MCP authorization spec), scoped per patient, and the server would take the patient from the
  token, not from a `patient` argument (today any local MCP client can pass `patient=`; see findings).

## Encryption

- In transit: TLS 1.2+ everywhere, including orchestrator → MCP server and → model provider.
- At rest: health records, memory and bottle-check results encrypted with AES-256 under a cloud KMS; per-patient data
  keys so one patient's deletion is a key deletion (crypto-shredding). Label photos are deleted once the caregiver
  confirms the extracted fields (A3 design).
- Model provider: health text leaves our system on every call. A real deployment needs a provider contract with zero
  data retention and no training on inputs, and a BAA for hospital deployments; the current provider (DeepSeek) is
  for the synthetic class prototype only.

## Logging and audit

- App logs: request ids, timings, token counts, tool names, error codes. No message text, replies, names or plan
  contents (A3 "logging without PHI"); 30-day retention.
- Audit log (append-only, tamper-evident, 1-year retention): sign-in, consent and caregiver changes, every record view,
  export and deletion, every tool call (tool, patient id hash, allowed or blocked and why), every emergency (tier-3)
  reply, every output-check failure and fallback, every support or break-glass access.
- The per-answer trace the app shows today ("How this answer was made") is the seed of this: it already records
  route, lookups, blocked calls, output check and memory write per answer.

## What the prototype enforces today

| Control | Status | Where |
|---|---|---|
| Patient set by the orchestrator, not the model | enforced, tested | `app/graph.py` tools node; `app/test_security.py` §2 |
| Model limited to three read tools; memory write orchestrator-only | enforced, tested | `QUESTION_TOOLS`; `app/test_security.py` §1 |
| Tool argument validation (paths, ids, lengths, types) | enforced, tested | `app/tools.py`; `app/test_security.py` §3 |
| Tool text cannot close the references block | enforced, tested (added 2026-12-05) | `app/graph.py` `_untag`; `app/test_security.py` §6 |
| MCP server local-only, rejects foreign Host/Origin | enforced (SDK protection, checked in A4) | `app/mcp_server.py`; `docs/workflow/CONTENT_PACK.md` |
| API key out of git | enforced | `.gitignore` (`.env`) |
| Session records and feedback out of git | enforced | `.gitignore` (`app/sessions/`) |
| Login, roles, consent | not built (one synthetic patient) | design above |
| Encryption at rest | not built: session records are plain JSON on disk | design above |
| Audit log | not built: per-answer trace only, not persisted | design above |
| MCP authentication | not built: any local client can pass `patient=` | design above |

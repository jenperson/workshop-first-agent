---
name: triage-policy
description: The team's rules for ticket severity and routing. Use whenever you triage, prioritize or escalate a support ticket.
---

# Ticket triage policy

## 1. Set the severity

| Severity | Meaning | Examples |
|---|---|---|
| P1 | Production is down or data is at risk | API returns errors for every request, security issue |
| P2 | A core feature is broken and there is no workaround | SDK crashes on install, auth fails for one region |
| P3 | Something is broken but there is a workaround, or it's a how-to question | Proxy setup, "how do I stream?" |
| P4 | Cosmetic | Typos, broken links in docs |

If the customer's tier is `enterprise`, raise the severity by one level (P3 becomes P2). P1 stays P1.

## 2. Decide what to do

- **P1 or P2:** escalate with `escalate_ticket`. Pick the owning team:
  - `platform`: the API itself (errors, latency, outages, auth)
  - `sdk`: a client library (`mistralai/client-python` and similar)
  - `docs`: documentation and READMEs
- **P3 or P4:** don't escalate. Draft a short reply to the customer instead. If the ticket names a
  GitHub repository, research it first so the reply is accurate.

## 3. Report back

Always end with one line in this format:

`<ticket id> · <severity> · <escalated to team | replied>`

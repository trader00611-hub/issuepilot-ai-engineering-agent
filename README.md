# IssuePilot

IssuePilot is an explainable engineering intake assistant built for the **Autonomous AI Product & Engineering Agent** assignment. A requester can describe a problem in plain language; the app opens a persistent case, makes an inspectable first classification, gathers context over multiple messages, retrieves relevant demo knowledge, drafts a product requirement when appropriate, and records decisions in an audit trail.

This is a learning project. The current classifier is a transparent keyword baseline, not an LLM. It never connects to production systems, edits source code, changes settings, or claims to have fixed an issue. Cases end in a review or escalation state that requires a human owner.

## Run locally

Requirements: Python 3.10 or later. No packages or API keys are required.

```powershell
python app.py
```

Open <http://127.0.0.1:8000>. Data is stored in `data/issuepilot.db` (SQLite). Stop the server with `Ctrl+C`. To reset the demo, stop the server and delete that database file; it is ignored by Git.

## Assignment coverage

| Brief requirement | Current implementation |
| --- | --- |
| Natural-language intake and dynamic follow-up | Case form, persisted conversation, missing-context prompts |
| Bug / feature / enhancement / operations classification | Explainable keyword scoring with confidence and audit event |
| Autonomous bug investigation | Demo-only lexical knowledge lookup and safe evidence summary; no production access |
| Product management and PRD | Structured draft with users, outcome, acceptance criteria, open questions, approval gate |
| Ownership and follow-up | Persistent case status, conversation, timestamps, visible event log |
| Historical knowledge | SQLite knowledge records for sample policy, issue, and product context |
| Human review and safety | Policy/configuration escalation; explicit product approval; no production mutation |
| Mandatory scenarios | Five quick-start examples; ambiguous bug, vague product request, policy ambiguity, failed validation, and conflicting requirements |
| Evaluation | `evaluation/cases.jsonl` is the initial expected-behavior set; expand and score it as features are added |

See [the build and learning guide](docs/LEARNING_GUIDE.md), [architecture](docs/ARCHITECTURE.md), and [decision log](docs/DECISIONS.md) for the detailed walkthrough.

## API sketch

- `GET /api/cases` lists cases.
- `GET /api/cases/{id}` returns the case, messages, retrieved evidence, generated PRD (when applicable), and audit events.
- `POST /api/cases` accepts `{"text":"..."}` and creates a case.
- `POST /api/cases/{id}/messages` accepts `{"text":"..."}` and continues its conversation.

## Known limits

- Classification and context extraction are heuristic. Confidence is a ranking hint, not a calibrated probability.
- Knowledge retrieval is simple word overlap over three seed records, not semantic search.
- The server binds only to loopback and has no authentication, role-based access control, rate limit, or deployment hardening.
- There are no real integrations, background jobs, notifications, pull requests, source-code execution, or production actions.
- The demo uses no LLM. A model adapter should be added only with structured outputs, evaluation, privacy controls, and tool authorization boundaries.

## GitHub checklist

Before publishing, review the repository visibility, replace the project description if desired, and verify no local database, secret, or personal data is staged. Suggested repository name: `issuepilot-ai-engineering-agent`.

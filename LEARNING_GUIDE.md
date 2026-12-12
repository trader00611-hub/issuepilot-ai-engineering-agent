# Build and learning guide

This guide explains the first version from the ground up. Read it while opening the code; the goal is that you can defend each choice in an interview and change the system yourself.

## 1. What problem are we solving?

The assignment describes an intake bottleneck: teams send incomplete reports, and engineers spend time asking for context before they can decide what to do. Our software turns a free-form report into a persistent workflow. A good assistant must do more than label text. It needs to remember the conversation, ask useful questions, use prior knowledge, explain its judgment, and stop when human authority is needed.

The key design principle is **bounded autonomy**. This demo can classify, ask, retrieve, draft, and escalate. It cannot change production. That line makes the prototype safe and easy to explain.

## 2. Languages and their jobs

- **Python** (`app.py`) is the server language. It receives HTTP requests, applies business rules, reads and writes SQLite, and returns JSON.
- **SQL** (inside `initialize`, plus the queries) defines and reads persistent records. SQLite is a small relational database stored in one local file.
- **HTML** (`web/index.html`) describes the page structure and form controls.
- **CSS** (`web/styles.css`) controls layout, colors, spacing, and responsive behavior.
- **JavaScript** (`web/app.js`) responds to clicks, calls the server with `fetch`, and renders returned case data.
- **JSON** is the format shared across browser and server, and also used for audit details and evaluation examples.

No framework is required in this first pass. We use the standard library to expose the mechanism, reduce setup friction, and make the demo reproducible. That is a conscious trade-off: a larger production app would use a maintained web framework and stronger authentication/validation.

## 3. Data model: what is stored and why?

Open `app.py` and find `initialize()`. The schema has four tables:

1. `cases` stores the latest workflow state: ID, title, status, category, confidence, original summary, accumulated facts, and timestamps.
2. `messages` stores each utterance as an ordered conversation. We do not overwrite earlier answers because context and auditability matter.
3. `audit` stores named events and a JSON detail object. This answers “why did the system choose this state?”
4. `knowledge` stores small reusable product, policy, or resolved-issue records.

All records use a generated UUID prefix as their case ID. Foreign keys ensure messages and audit events point at an existing case. `connect()` enables SQLite foreign-key checking on every connection. `with connect() as db` commits a successful unit of work or rolls it back on an exception.

The demo stores `facts` as JSON inside a text field because this small prototype has evolving, sparse facts. A larger system should normalize important fields, version schema changes, encrypt sensitive data, define retention, and distinguish trusted evidence from user statements.

## 4. Request lifecycle

1. The browser submits the original text to `POST /api/cases`.
2. `Handler.do_POST()` parses JSON and calls `create_case()`.
3. `classify()` scores phrases against four transparent categories.
4. `missing_context()` checks which high-value details appear absent.
5. `create_case()` inserts the case, the first message, and a `case_created` audit event in SQLite.
6. `case_snapshot()` combines stored state with messages, audit, retrieved knowledge, and an optional PRD.
7. The server serializes the snapshot to JSON. The browser escapes text and displays it.
8. A follow-up takes the same path through `reply()`, which records the utterance, revisits classification, advances status, adds an assistant response, and records two audit events.

The response is reconstructed from durable records, so refreshing the page does not lose the case.

## 5. Algorithms, carefully explained

### Keyword classification (`classify`)

For each category, the code checks whether phrases occur in the lowercased report. Each match adds two points. A special after-7-PM pattern adds operations points because the assignment explicitly calls out a policy/configuration ambiguity. The highest score wins. Ties become `uncertain`. A simple score-to-number mapping produces the displayed “confidence.”

This is a baseline scoring algorithm. It is deterministic and inspectable, but has known flaws: phrases can be negated (“not a bug”), wording can be novel, categories can overlap, and the score is not statistically calibrated. Never describe its confidence as “92% likely to be right.” Later we should measure precision/recall on labeled examples, compare a model, and calibrate confidence.

### Context gathering (`missing_context`)

This is a slot-filling algorithm. It defines four useful information slots: affected users, frequency/time, concrete example, and expected-versus-actual behavior. For each slot, it searches the request plus saved facts for indicator phrases. It asks about slots with no indicators, capped at two questions per reply to keep the interaction manageable.

The weakness is visible: keyword presence does not prove the information is adequate. A robust version stores typed facts with provenance and confidence, and generates a next question based on impact and uncertainty.

### Knowledge retrieval (`retrieve`)

The code tokenizes the query into words, removes short tokens, counts each word if it appears in a knowledge record, then sorts by overlap. This is a tiny lexical ranking method. It is transparent but does not understand synonyms. At scale, we could compare full-text search, BM25, or vector embeddings. Whatever method we choose, results must be treated as evidence with source and freshness, not ground truth.

### PRD assembly (`make_prd`)

This first draft is a deterministic template. It carries forward the problem statement and explicit facts, then marks unknown users or metrics as needing confirmation. It includes starter acceptance criteria and open questions. It does not invent a target metric. The reviewer/owner remains accountable for approving scope.

## 6. Workflow and statuses

- `needs_context`: one or more useful context slots remain.
- `review`: initial report is sufficiently specific for a human triage pass.
- `awaiting_product_review`: a feature/enhancement has a draft; a product owner must approve.
- `escalated`: a policy or configuration owner must verify the rule.
- `ready_for_engineering`: context is assembled for engineering review, with no claim that code was changed.

These are workflow labels, not proof of resolution. Next, add explicit transitions, role checks, owner assignment, blockers, requester confirmation, reopen behavior, and status history.

## 7. Safety boundaries

The assistant can suggest and organize work but has no integration capable of touching production. After-hours calling is routed to an authorized policy owner; it is never “fixed” by changing a setting. Product output requires approval. A real bug-fix agent would need a sandbox, read-only integrations first, scoped permissions, test execution, a human-reviewed pull request, and a hard prohibition on direct production writes.

## 8. Frontend walkthrough

`index.html` defines sidebar, scenario buttons, case list, detail panel, and new-case modal. `styles.css` is presentation only. `app.js` uses `fetch()` for HTTP and updates the page without reloading. `esc()` replaces HTML-significant characters before user content is inserted into HTML; output escaping is essential because descriptions are untrusted text. The UI is intentionally light: state and decisions live on the server, not only in browser memory.

## 9. How to discuss it in an interview

Start with the user problem and the autonomy boundary. Then explain the data model and the request lifecycle. For the algorithm question, distinguish the current interpretable heuristic from a future LLM: the model may help interpret flexible language, while deterministic policy code owns workflow transitions and tool permissions. Explain evaluation as a separate concern: build a labeled dataset, test category quality and question usefulness, test safety invariants, and track latency/cost if a model is introduced.

Be candid about limitations. A strong engineer does not claim a heuristic is production AI. They explain what works, what evidence would be required to expand autonomy, and how failures are detected and recovered from.

## 10. Suggested seven-day path

1. Run the app and draw the request lifecycle yourself.
2. Trace each SQL table and add one new audit event.
3. Improve classification with labeled examples and measurable metrics.
4. Improve fact extraction and avoid redundant follow-up questions.
5. Implement conflict handling with immutable requirement versions and stakeholder approval.
6. Add safe bug-investigation tools over a local sample app; simulate test failure and escalation.
7. Rehearse the five assignment scenarios, review limitations, prepare a short demo, and publish.

The initial version intentionally prioritizes a working end-to-end loop. The listed work is the next implementation backlog, not a claim that all assignment requirements are already complete.

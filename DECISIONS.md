# Decision log

## D-001: Standard library before frameworks

**Decision:** Build the first end-to-end version with Python's standard library, SQLite, and a vanilla browser UI.

**Reason:** The assignment values problem solving over framework count. A no-install setup makes the demo reproducible and exposes HTTP, persistence, and workflow mechanics for learning.

**Trade-off:** We must add production-grade validation, security, and maintainability ourselves if the project grows.

## D-002: Deterministic baseline before an LLM

**Decision:** Use explicit keyword scoring and slot checks for the first version.

**Reason:** Every outcome can be reproduced and explained while we build the evaluation set. It avoids hiding behavior behind a model and works without credentials.

**Trade-off:** It is brittle with paraphrases, negation, and overlap. Treat confidence as a heuristic score, and improve only against measured examples.

## D-003: Persist conversation and audit separately

**Decision:** Store user/assistant messages and workflow events as different records.

**Reason:** Conversation tells us what was said; audit events tell us what the system decided and why. Keeping both supports investigation and accountability.

## D-004: No production mutation

**Decision:** This prototype has no production integrations or source-code execution.

**Reason:** The assignment requires unauthorized production changes to be prohibited. Human review and explicit escalation are part of the product behavior.

## D-005: Draft, never invent, product metrics

**Decision:** PRDs identify missing success measures and open questions rather than silently filling them in.

**Reason:** The productivity scenario is underspecified. A metric can change behavior and needs stakeholder agreement.

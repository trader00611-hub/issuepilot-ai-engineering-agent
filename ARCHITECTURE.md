# Architecture

```text
Browser (HTML/CSS/JavaScript)
        | JSON over HTTP
        v
Python standard-library HTTP server
   | intake / classification / slot checks / retrieval / PRD
   v
SQLite: cases | messages | audit | knowledge
```

## Boundaries

- The browser is a view and input layer. It is not trusted with workflow decisions.
- The HTTP handler validates the route and decodes JSON, then delegates to small domain functions.
- Domain functions (`classify`, `missing_context`, `retrieve`, `make_prd`, `create_case`, `reply`) are intentionally separate so each can be explained and changed independently.
- SQLite is the source of truth for conversations and status. `case_snapshot` builds a read model for the UI.
- The knowledge table contains synthetic demonstration context only.

## Reliability and security notes

The demo uses parameterized SQL, JSON parsing, foreign-key enforcement, and HTML output escaping. It binds to `127.0.0.1`. It is not production-ready: no authentication/authorization, CSRF defense, request size limits, schema migration tool, structured operational logging, or rate limiting. For a deployed service, use a framework, define roles and permissions, validate request sizes and schemas, protect personal data, and add migrations and observability.

## How to evolve toward an AI agent

Keep language-model interpretation behind a small adapter that returns a validated schema: intent, facts with source spans, uncertainty, and suggested next question. Keep policy checks, workflow state changes, and tool authorization in deterministic server code. Add integrations in read-only mode first. For code changes, use isolated workspaces, allow-listed commands, tests, and human review. Persist tool inputs, outputs, versions, and approvals in the audit trail. Evaluate each model or prompt change against a fixed dataset before release.

"""IssuePilot: a small, explainable autonomous engineering intake demo.

This first version uses only Python's standard library. The decision engine is
deliberately deterministic so a reviewer can inspect every rule and reproduce
every result without API credentials or model-specific behavior.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
DB_PATH = ROOT / "data" / "issuepilot.db"
PORT = 8000


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS cases (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,
            category TEXT NOT NULL, confidence REAL NOT NULL,
            summary TEXT NOT NULL, facts TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(id),
            role TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(id),
            event TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, title TEXT NOT NULL,
            body TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """)
        if db.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0] == 0:
            examples = [
                ("resolved_bug", "Collection dashboard discrepancy", "Collections dashboard uses payment_attempts instead of settled_payments; compare the chosen date window and timezone before changing code."),
                ("policy", "Calling window policy", "Outbound calls are blocked after 7 PM local time by an approved compliance policy. Treat this as a configuration/policy question until policy ownership confirms otherwise."),
                ("product_doc", "Agent productivity signals", "Candidate measures include cases resolved per shift, median handle time, customer satisfaction, and reopen rate. Do not optimize a single metric without stakeholder approval."),
            ]
            db.executemany("INSERT INTO knowledge(kind,title,body,created_at) VALUES(?,?,?,?)", [(*row, now()) for row in examples])


def classify(text: str, history: list[str]) -> tuple[str, float, list[str]]:
    """Return a transparent keyword baseline, not a claim of model certainty."""
    t = text.lower()
    scores = {"bug": 0, "feature": 0, "enhancement": 0, "operations": 0}
    terms = {
        "bug": ("broken", "not working", "incorrect", "wrong", "error", "fail", "doesn't", "not allowing", "missing"),
        "feature": ("need an option", "we need", "add a", "new feature", "would like", "create a", "feature"),
        "enhancement": ("improve", "faster", "easier", "enhance", "productivity"),
        "operations": ("configuration", "config", "policy", "after 7 pm", "permission", "slow", "dialer"),
    }
    for label, words in terms.items():
        scores[label] = sum(2 if phrase in t else 0 for phrase in words)
    # Productivity/improvement intent is more specific than the generic phrase
    # "we need", so prefer enhancement when both broad signals are present.
    if any(word in t for word in ("improve", "productivity", "enhance")):
        scores["enhancement"] += 1
    if "after 7 pm" in t or "after 7 p.m." in t:
        scores["operations"] += 3
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    label, score = ranked[0]
    confidence = min(0.95, 0.52 + score * 0.07) if score else 0.4
    if score and len(ranked) > 1 and ranked[1][1] == score:
        label, confidence = "uncertain", 0.48
    if not score:
        label, confidence = "uncertain", 0.4
    reason = [f"Matched {phrase!r}" for phrase in terms.get(label, ()) if phrase in t]
    if label == "uncertain":
        reason = ["No decisive category phrase; ask for examples and expected outcome."]
    return label, confidence, reason


def missing_context(text: str, facts: dict) -> list[str]:
    """Dynamic slot check: ask only for high-value facts not already supplied."""
    t = (text + " " + " ".join(str(v) for v in facts.values())).lower()
    checks = [
        ("affected users or team", ("agent", "customer", "team", "users", "everyone")),
        ("when it started or how often it happens", ("today", "since", "always", "sometimes", "every", "yesterday", "started")),
        ("one concrete example or affected record", ("example", "record", "id ", "case ", "screenshot", "number")),
        ("expected behavior and the observed result", ("expected", "should", "instead", "actual", "shows", "displaying", "not allowing")),
    ]
    return [question for question, indicators in checks if not any(term in t for term in indicators)]


def retrieve(text: str) -> list[dict]:
    """Tiny lexical retrieval over the demo knowledge table."""
    words = {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 3}
    with connect() as db:
        rows = db.execute("SELECT kind,title,body FROM knowledge").fetchall()
    ranked = []
    for row in rows:
        haystack = (row["title"] + " " + row["body"]).lower()
        overlap = sum(word in haystack for word in words)
        if overlap:
            ranked.append((overlap, dict(row)))
    return [item for _, item in sorted(ranked, key=lambda item: item[0], reverse=True)[:3]]


def event(db: sqlite3.Connection, case_id: str, name: str, detail: dict) -> None:
    db.execute("INSERT INTO audit(case_id,event,detail,created_at) VALUES(?,?,?,?)", (case_id, name, json.dumps(detail), now()))


def case_snapshot(case_id: str) -> dict:
    with connect() as db:
        case = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if not case:
            raise KeyError(case_id)
        messages = db.execute("SELECT role,body,created_at FROM messages WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
        audit = db.execute("SELECT event,detail,created_at FROM audit WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
    result = dict(case)
    result["facts"] = json.loads(result["facts"])
    result["messages"] = [dict(row) for row in messages]
    result["audit"] = [{**dict(row), "detail": json.loads(row["detail"])} for row in audit]
    result["evidence"] = retrieve(result["summary"] + " " + " ".join(result["facts"].values()))
    result["prd"] = make_prd(result) if result["category"] in ("feature", "enhancement") else None
    return result


def make_prd(case: dict) -> dict:
    facts = case["facts"]
    return {
        "problem": case["summary"],
        "users": facts.get("users", "Needs stakeholder confirmation"),
        "outcome": facts.get("success_metric", "Needs a measurable success metric"),
        "acceptance_criteria": ["User can complete the agreed workflow.", "Existing permissions and policy constraints remain enforced.", "Outcome is measurable and reviewed with affected users."],
        "open_questions": ["Which user group is in scope?", "What baseline and target measure success?", "Which edge cases and dependencies must be covered?"],
        "approval": "Product stakeholder approval required before implementation.",
    }


def create_case(text: str, title: str = "") -> dict:
    if not text.strip():
        raise ValueError("Describe the problem before submitting")
    case_id = str(uuid.uuid4())[:8]
    category, confidence, reasons = classify(text, [])
    lower = text.lower()
    failure = any(term in lower for term in ("tests fail", "test cases fail", "tests failed", "test failed"))
    conflict = any(term in lower for term in ("contradict", "conflicting requirement", "conflicting requirements", "stakeholder disagrees", "previously agreed"))
    status = "validation_failed" if failure else "conflict_review" if conflict else "needs_context" if missing_context(text, {}) else "review"
    summary = text.strip()
    with connect() as db:
        db.execute("INSERT INTO cases VALUES(?,?,?,?,?,?,?,?,?)", (case_id, title.strip() or summary[:72], status, category, confidence, summary, "{}", now(), now()))
        db.execute("INSERT INTO messages(case_id,role,body,created_at) VALUES(?,?,?,?)", (case_id, "user", summary, now()))
        event(db, case_id, "case_created", {"classification": category, "confidence": confidence, "reasons": reasons})
        if category == "operations":
            event(db, case_id, "safe_escalation", {"reason": "Possible policy/configuration restriction; no system changes performed."})
        if failure:
            answer = "The proposed resolution failed validation. I’ve recorded the failure and stopped the workflow for engineering investigation; no change is considered resolved."
            db.execute("INSERT INTO messages(case_id,role,body,created_at) VALUES(?,?,?,?)", (case_id, "assistant", answer, now()))
            event(db, case_id, "validation_failed", {"action": "stop_and_escalate", "production_change": False})
        if conflict:
            answer = "Potentially conflicting stakeholder information is preserved for product-owner review. Earlier requirements will not be overwritten silently."
            db.execute("INSERT INTO messages(case_id,role,body,created_at) VALUES(?,?,?,?)", (case_id, "assistant", answer, now()))
            event(db, case_id, "conflict_detected", {"action": "preserve_history_and_request_owner_decision"})
    return case_snapshot(case_id)


def reply(case_id: str, text: str) -> dict:
    if not text.strip():
        raise ValueError("Message cannot be blank")
    with connect() as db:
        row = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if not row:
            raise KeyError(case_id)
        facts = json.loads(row["facts"])
        db.execute("INSERT INTO messages(case_id,role,body,created_at) VALUES(?,?,?,?)", (case_id, "user", text.strip(), now()))
        # Capture explicit facts from free text using small, inspectable rules.
        facts.setdefault("follow_up", []).append(text.strip())
        combined = row["summary"] + " " + " ".join(facts["follow_up"])
        category, confidence, reasons = classify(combined, facts["follow_up"])
        questions = missing_context(combined, facts)
        failure = any(term in combined.lower() for term in ("tests fail", "test cases fail", "tests failed", "test failed"))
        conflict = any(term in combined.lower() for term in ("contradict", "conflicting requirement", "conflicting requirements", "stakeholder disagrees", "previously agreed"))
        if failure:
            answer = "The proposed resolution failed validation. I’ve recorded the failure and stopped the workflow for engineering investigation; no change is considered resolved."
            status = "validation_failed"
        elif conflict:
            answer = "I found potentially conflicting stakeholder information. The earlier requirement is preserved, and this case needs an explicit product-owner decision before the PRD changes."
            status = "conflict_review"
        elif questions:
            answer = "Thanks, I’ve added that to the case. To investigate well, could you share: " + "; ".join(questions[:2]) + "?"
            status = "needs_context"
        elif category in ("feature", "enhancement"):
            answer = "I have enough context for a draft product requirement. I’m marking assumptions and approval gaps explicitly so they can be reviewed before implementation."
            status = "awaiting_product_review"
        elif category == "operations":
            answer = "This may be an intentional policy or configuration rule. I’ve preserved the evidence and escalated it for an authorized owner to verify; the system will not change production settings."
            status = "escalated"
        else:
            answer = "The report is ready for engineering review with the gathered context and related knowledge attached. No production change was made."
            status = "ready_for_engineering"
        db.execute("UPDATE cases SET status=?,category=?,confidence=?,facts=?,updated_at=? WHERE id=?", (status, category, confidence, json.dumps(facts), now(), case_id))
        db.execute("INSERT INTO messages(case_id,role,body,created_at) VALUES(?,?,?,?)", (case_id, "assistant", answer, now()))
        event(db, case_id, "classification_updated", {"category": category, "confidence": confidence, "reasons": reasons})
        event(db, case_id, "workflow_step", {"status": status, "questions_remaining": questions})
    return case_snapshot(case_id)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/cases":
            with connect() as db:
                rows = db.execute("SELECT id,title,status,category,confidence,updated_at FROM cases ORDER BY updated_at DESC").fetchall()
            return self.send_json({"cases": [dict(row) for row in rows]})
        if path.startswith("/api/cases/"):
            try:
                return self.send_json(case_snapshot(path.rsplit("/", 1)[-1]))
            except KeyError:
                return self.send_json({"error": "Case not found"}, 404)
        if path in ("/", "/index.html"):
            body = (ROOT / "web" / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/web/"):
            file = ROOT / path.lstrip("/")
            if file.is_file() and file.parent == ROOT / "web":
                body = file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8" if file.suffix == ".js" else "text/css; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        self.send_json({"error": "Not found"}, 404)

    def do_POST(self) -> None:
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            path = urlparse(self.path).path
            if path == "/api/cases":
                result = create_case(payload.get("text", ""), payload.get("title", ""))
            elif path.startswith("/api/cases/") and path.endswith("/messages"):
                result = reply(path.split("/")[3], payload.get("text", ""))
            else:
                return self.send_json({"error": "Not found"}, 404)
            self.send_json(result, 201)
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json({"error": str(exc)}, 400)
        except KeyError:
            self.send_json({"error": "Case not found"}, 404)


if __name__ == "__main__":
    initialize()
    print(f"IssuePilot running at http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

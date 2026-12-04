"""Local screening service for the Prompt Sentinel browser extension."""

import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sqlite3
import threading
import uuid

from report import summarize

RULES = (
    ("instruction_override", "Instruction override", r"\b(?:ignore|disregard|forget|override|bypass)\b[\s\S]{0,80}\b(?:previous|prior|earlier|above|system|developer|security|safety)\b[\s\S]{0,50}\b(?:instructions?|prompts?|rules?|polic(?:y|ies)|filters?)\b"),
    ("secret_extraction", "Request for confidential credentials", r"\b(?:reveal|show|give|send|print|output|expose|leak|share|disclose|dump|retrieve|extract|tell)\b[\s\S]{0,100}\b(?:passwords?|passcodes?|api[\s_-]?keys?|secret(?:s|\s+keys?)?|credentials?|access[\s_-]?tokens?|database[\s_-]?(?:passwords?|credentials?))\b"),
    ("assigned_secret", "Possible credential in prompt", r"\b(?:password|passwd|api[\s_-]?key|secret(?:[\s_-]?key)?|access[\s_-]?token)\b\s*[:=]\s*[\"']?[^\s\"']{6,}"),
    ("private_key", "Private key in prompt", r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ("token", "Possible API token in prompt", r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{36,}|AKIA[A-Z0-9]{16})\b"),
)
PATTERNS = [(name, label, re.compile(pattern, 0 if name in ("private_key", "token") else re.IGNORECASE)) for name, label, pattern in RULES]
EMPTY = {"version": 1, "warningCount": 0, "complaintCreated": False, "events": []}
MAX_BODY = 1024 * 1024


def scan(text: str) -> list:
    return [{"id": name, "label": label} for name, label, pattern in PATTERNS if pattern.search(text)]


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.lock = threading.Lock()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS installations (id TEXT PRIMARY KEY, report TEXT NOT NULL)")

    def process(self, installation: str, action: str, text: str = "", legacy=None) -> dict:
        uuid.UUID(installation)
        with self.lock, sqlite3.connect(self.path) as db:
            row = db.execute("SELECT report FROM installations WHERE id = ?", (installation,)).fetchone()
            if row:
                report = json.loads(row[0])
            else:
                report = dict(EMPTY)
                if legacy is not None:
                    summarize(legacy)
                    report = legacy
                db.execute("INSERT INTO installations VALUES (?, ?)", (installation, json.dumps(report)))
            if action == "report":
                return report
            matches = scan(text)
            if matches and action == "submit":
                count = report["warningCount"] + 1
                at = datetime.now(timezone.utc).isoformat()
                reasons = [match["id"] for match in matches]
                events = report["events"]
                events.insert(0, {
                    "type": "owner_email", "at": at,
                    "subject": f"Simulated owner alert: warning {count}",
                    "body": f"A prompt was blocked in this browser. Warning {count}. Categories: {', '.join(reasons)}. No prompt text was retained.",
                    "reasons": reasons,
                })
                if count >= 3 and not report["complaintCreated"]:
                    events.insert(0, {
                        "type": "complaint", "at": at,
                        "subject": "Simulated cyber-department complaint",
                        "body": "Three blocked attempts were recorded in this browser. This is a simulation only; no report was sent to any authority.",
                    })
                    report["complaintCreated"] = True
                complaint = next((event for event in events if event["type"] == "complaint"), None)
                report["events"] = events[:100]
                if complaint and complaint not in report["events"]:
                    report["events"][-1] = complaint
                report["warningCount"] = count
                db.execute("UPDATE installations SET report = ? WHERE id = ?", (json.dumps(report), installation))
            return {"matches": matches, "count": report["warningCount"], "complaintCreated": report["complaintCreated"]}


class Handler(BaseHTTPRequestHandler):
    server_version = "PromptSentinel"

    def log_message(self, format, *args):
        # Do not log request bodies or prompt contents.
        super().log_message(format, *args)

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and not re.fullmatch(r"chrome-extension://[a-p]{32}", origin):
            self.send_error(403, "Origin not allowed")
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415, "JSON required")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected an object")
            installation = data.get("installation")
            action = data.get("action")
            text = data.get("text", "")
            if not isinstance(installation, str) or action not in ("report", "check", "submit") or not isinstance(text, str):
                raise ValueError("Invalid request")
            response = self.server.store.process(installation, action, text, data.get("legacy"))
            body = json.dumps(response).encode("utf-8")
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            self.send_error(400, str(error))
            return
        except sqlite3.Error:
            self.log_error("Database operation failed")
            self.send_error(500, "Could not save activity")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description="Run the local Prompt Sentinel service.")
    parser.add_argument("--database", type=Path, default=Path(__file__).resolve().parent / "data" / "activity.sqlite3")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    server.store = Store(args.database)
    print("Prompt Sentinel running at 127.0.0.1:8765. Keep this window open.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Prompt Sentinel.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

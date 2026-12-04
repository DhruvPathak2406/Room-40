"""Summarize a Prompt Sentinel JSON export without displaying prompt content."""

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import sys

REASONS = {"instruction_override", "secret_extraction", "assigned_secret", "private_key", "token"}


def summarize(data: object) -> str:
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Expected a version 1 Prompt Sentinel export.")
    count = data.get("warningCount")
    complaint = data.get("complaintCreated")
    events = data.get("events")
    if type(count) is not int or count < 0 or type(complaint) is not bool or not isinstance(events, list):
        raise ValueError("Invalid warning count, complaint flag, or events list.")
    if complaint != (count >= 3):
        raise ValueError("Complaint flag does not match the three-warning threshold.")
    categories: Counter[str] = Counter()
    emails = 0
    complaints = 0
    for event in events:
        if not isinstance(event, dict) or event.get("type") not in ("owner_email", "complaint"):
            raise ValueError("Invalid event type.")
        try:
            datetime.fromisoformat(event["at"].replace("Z", "+00:00"))
        except (KeyError, AttributeError, TypeError, ValueError) as error:
            raise ValueError("Invalid event timestamp.") from error
        reasons = event.get("reasons", [])
        if not isinstance(reasons, list) or not all(isinstance(reason, str) and reason in REASONS for reason in reasons):
            raise ValueError("Invalid event categories.")
        if event["type"] == "owner_email":
            emails += 1
            categories.update(reasons)
        else:
            complaints += 1
    if emails > count or complaints != int(complaint) or len(events) > 100:
        raise ValueError("Event counts do not match the warning status.")
    lines = [
        "Prompt Sentinel report (simulation only)",
        f"Blocked attempts: {count}",
        f"Retained simulated owner alerts: {emails}",
        f"Simulated complaint: {'yes' if complaint else 'no'}",
        "Retained alert categories:",
    ]
    lines.extend(f"  {category}: {total}" for category, total in sorted(categories.items()))
    if not categories:
        lines.append("  None available")
    lines.append("Activity is local and may be truncated; no emails or complaints were sent.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize a Prompt Sentinel activity export.")
    parser.add_argument("export", type=Path, help="Path to the JSON file exported from the extension")
    args = parser.parse_args()
    try:
        data = json.loads(args.export.read_text(encoding="utf-8"))
        print(summarize(data))
    except (OSError, ValueError) as error:
        print(f"Cannot read report: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

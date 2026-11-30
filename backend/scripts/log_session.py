"""Append one real test session row. Use your own observations only."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path

FIELDS = [
    "timestamp", "noise_level", "speaker", "device", "utterance",
    "expected_intent", "expected_amount", "intent_correct", "amount_correct",
    "name_correct", "clarification_shown", "notes",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--noise", required=True, choices=["low", "medium", "high"])
    parser.add_argument("--speaker", required=True, help="e.g. shopkeeper, customer, researcher")
    parser.add_argument("--device", required=True, help="e.g. Android Chrome, iPhone Safari")
    parser.add_argument("--utterance", required=True)
    parser.add_argument("--intent", default="")
    parser.add_argument("--amount", default="")
    parser.add_argument("--intent-correct", choices=["yes", "no"], required=True)
    parser.add_argument("--amount-correct", choices=["yes", "no"], required=True)
    parser.add_argument("--name-correct", choices=["yes", "no"], required=True)
    parser.add_argument("--clarification", choices=["yes", "no"], required=True)
    parser.add_argument("--notes", default="")
    parser.add_argument("--out", default="evals/sessions.csv")
    args = parser.parse_args()

    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "noise_level": args.noise,
            "speaker": args.speaker,
            "device": args.device,
            "utterance": args.utterance,
            "expected_intent": args.intent,
            "expected_amount": args.amount,
            "intent_correct": args.intent_correct,
            "amount_correct": args.amount_correct,
            "name_correct": args.name_correct,
            "clarification_shown": args.clarification,
            "notes": args.notes,
        })
    print(f"Logged to {path}")


if __name__ == "__main__":
    main()

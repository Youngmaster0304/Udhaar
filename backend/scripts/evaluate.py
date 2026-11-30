"""Evaluate the parser against YOUR CSV. No invented data, no built-in results.

CSV columns:
  utterance, intent, customer, amount, confidence, alt1, alt2

Example:
  python scripts/evaluate.py --csv ../evals/utterances.example.csv

Every number in the output is computed from the supplied rows.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from urllib.parse import quote

from app.parser import CustomerRecord, parse_utterance

DEMO_CUSTOMERS = [
    CustomerRecord(1, "Sharma", "शर्मा"),
    CustomerRecord(2, "Ramesh", "रमेश"),
    CustomerRecord(3, "Sunita", "सुनीता"),
    CustomerRecord(4, "Imran", "इमरान"),
    CustomerRecord(5, "Lakshmi", "लक्ष्मी"),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Path to your labelled utterance CSV")
    parser.add_argument("--out", default=None, help="Optional Markdown output path")
    args = parser.parse_args()

    path = Path(args.csv)
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    if not rows:
        raise SystemExit("CSV has no rows")

    total = len(rows)
    intent_ok = amount_ok = name_ok = clarified = 0
    failures: list[str] = []
    computed: list[dict] = []

    for index, row in enumerate(rows, start=2):
        utterance = (row.get("utterance") or "").strip()
        expected_intent = (row.get("intent") or "").strip()
        expected_customer = (row.get("customer") or "").strip()
        expected_amount_raw = (row.get("amount") or "").strip()
        expected_amount = int(expected_amount_raw) if expected_amount_raw else None
        confidence = float(row["confidence"]) if row.get("confidence") else None
        alternatives = []
        for key in ("alt1", "alt2"):
            text = (row.get(key) or "").strip()
            if text:
                alternatives.append({"transcript": text, "confidence": 0.8})

        result = parse_utterance(
            utterance,
            alternatives=alternatives,
            customers=DEMO_CUSTOMERS,
            confidence=confidence,
        )
        actual_customer = result["customer"]["name"] if result["customer"] else ""
        ok_intent = (not expected_intent) or result["intent"] == expected_intent
        ok_amount = expected_amount is None or result["amount"] == expected_amount
        ok_name = (not expected_customer) or actual_customer == expected_customer
        intent_ok += int(ok_intent)
        amount_ok += int(ok_amount)
        name_ok += int(ok_name)
        clarified += int(bool(result["needs_clarification"]))
        if not (ok_intent and ok_amount and ok_name):
            failures.append(
                f"row {index}: '{utterance}' -> intent={result['intent']} "
                f"customer={actual_customer or '-'} amount={result['amount']} "
                f"(expected {expected_intent or '-'}, {expected_customer or '-'}, {expected_amount})"
            )
        computed.append({"row": index, "result": result})

    def pct(value: int) -> str:
        return f"{(100 * value / total):.1f}%" if total else "n/a"

    table = f"""# Evaluation results

Input: `{path}`  
Rows: {total}  
Generated from supplied rows only.

| Metric | Correct | Total | Accuracy |
|---|---:|---:|---:|
| Intent | {intent_ok} | {total} | {pct(intent_ok)} |
| Amount | {amount_ok} | {total} | {pct(amount_ok)} |
| Name | {name_ok} | {total} | {pct(name_ok)} |
| Clarification rate | {clarified} | {total} | {pct(clarified)} |

## Failures
{chr(10).join('- ' + line for line in failures) if failures else '- None'}
"""
    print(table)
    if args.out:
        Path(args.out).write_text(table, encoding="utf-8")
        print(f"Written to {args.out}")

    print("\nPlain-language summary:")
    print(
        f"On {total} supplied utterances, intent was right {intent_ok}/{total}, "
        f"amount {amount_ok}/{total}, customer {name_ok}/{total}. "
        f"The app asked for clarification on {clarified}/{total}. "
        "Do not report these as interview evidence; they describe this test file only."
    )

    # Keep a machine-readable copy next to the Markdown when requested.
    if args.out:
        Path(args.out).with_suffix(".json").write_text(
            json.dumps({"rows": computed, "summary": {
                "total": total, "intent_ok": intent_ok,
                "amount_ok": amount_ok, "name_ok": name_ok, "clarified": clarified,
            }}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()

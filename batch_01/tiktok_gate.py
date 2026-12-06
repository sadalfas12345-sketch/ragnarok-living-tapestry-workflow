"""Fail-closed gate for the TikTok caption handoff."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / "production_feedback_gates.json").read_text(encoding="utf-8"))["tiktok_caption"]


def validate(caption: str) -> dict:
    errors = []
    length = len(caption)
    if length < int(POLICY["min_characters"]) or length > int(POLICY["max_characters"]):
        errors.append(f"TikTok caption must be {POLICY['min_characters']}-{POLICY['max_characters']} characters; got {length}")
    if not caption.startswith(str(POLICY["must_begin_with"])):
        errors.append(f"TikTok caption must begin with {POLICY['must_begin_with']!r}")
    return {"status": "PASS" if not errors else "FAIL", "characters": length, "errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("caption")
    args = parser.parse_args()
    print(json.dumps(validate(args.caption), ensure_ascii=False, indent=2))

"""Detect and resolve likely proper names before script gates run.

The resolver is deterministic by default. An optional local LLM or lookup
endpoint can enrich unknown names without changing the authoritative script.
Unknown candidates are returned to the hard gate rather than guessed silently.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT / "proper_name_catalog.json").read_text(encoding="utf-8-sig"))
PRONUNCIATIONS = json.loads((ROOT / "pronunciation_lexicon.json").read_text(encoding="utf-8-sig"))

COMMON_NON_NAMES = {
    "What", "If", "The", "A", "An", "In", "On", "At", "But", "And", "Then",
    "He", "She", "They", "It", "Few", "Other", "This", "That", "When", "While",
    "Either", "Later", "Every", "Their", "Yet", "Lord", "Lady", "General",
    "King", "Queen", "Prince", "Princess", "Official", "Captain", "Terrible",
    "Price", "Loyalty", "Ronin", "Forty-Seven",
    "After", "Before", "Only", "Some", "Many", "As", "For", "From", "By", "Into",
    "Greek", "Egyptian", "Maya", "Kiche", "K’iche’", "Athenian", "Cretan", "Bronze",
    "Age", "Mesopotamian", "Japanese", "Indian", "Chinese", "Roman", "English",
    "Irish", "Where", "Seasons", "Still", "Her", "One", "Help", "Death",
    "Epic", "Together", "Cedar", "Forest", "Days", "Terrified", "Even", "His", "Neither", "Creon's", "Without",
    "Arabian", "Nights", "Night", "Each", "Over",
}


def _canonical_known_names() -> set[str]:
    return {str(x).casefold() for x in [*CATALOG.keys(), *PRONUNCIATIONS.keys()]}


def find_name_candidates(text: str) -> list[str]:
    """Find likely names, including a new capitalized creature or person."""
    candidates: list[str] = []
    known = _canonical_known_names()
    for name in [*CATALOG.keys(), *PRONUNCIATIONS.keys()]:
        if re.search(rf"\b{re.escape(str(name))}\b", text, re.IGNORECASE):
            candidates.append(str(name))
    # Mid-sentence capitalized words after an article or name-bearing verb are
    # likely entities such as "the Minotaur", even when absent from catalogs.
    pattern = r"\b(?:the|a|an|meets|confront|follows|sees|named|called|from)\s+([A-Z][\w’'À-ÖØ-öø-ÿ-]{2,}(?:\s+[A-Z][\w’'À-ÖØ-öø-ÿ-]{2,})?)"
    for match in re.finditer(pattern, text):
        candidate = match.group(1).strip(" ,.;:!?\"'”")
        if candidate in COMMON_NON_NAMES or candidate.casefold() in {x.casefold() for x in candidates}:
            continue
        if candidate.split()[0] in COMMON_NON_NAMES:
            continue
        candidates.append(candidate)
    return list(dict.fromkeys(candidates))


def resolve_unknown(name: str, context: str) -> dict[str, str] | None:
    """Resolve through a configured local LLM or lookup service.

    The endpoint must return JSON with `name`, `is_proper_name`, and optional
    `intro` and `pronunciation`. No network call is made unless explicitly
    configured by the workflow environment.
    """
    model = os.environ.get("LIVING_TAPESTRIES_LOCAL_LLM_MODEL", "qwen3.5:4b").strip()
    prompt = (
        "Return JSON only with keys is_proper_name, name, intro, pronunciation. "
        "Classify the capitalized term in context. is_proper_name must be false "
        "for ordinary adjectives, places used as adjectives, generic titles, "
        "or common nouns. If true, intro must be a spoiler-free role of at most "
        "six words.\nTERM: " + name + "\nCONTEXT: " + context
    )
    if os.environ.get("LIVING_TAPESTRIES_DISABLE_LOCAL_LLM", "").lower() not in {"1", "true", "yes"}:
        try:
            completed = subprocess.run(
                ["ollama", "run", model, "--format", "json", "--think=false", "--hidethinking", prompt],
                check=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=8,
            )
            result = json.loads(completed.stdout.strip())
            if isinstance(result, dict) and isinstance(result.get("response"), str):
                result = json.loads(result["response"])
            if isinstance(result, dict):
                return {k: str(result[k]) for k in ("name", "intro", "pronunciation", "is_proper_name") if k in result}
        except Exception:
            pass
    endpoint = os.environ.get("LIVING_TAPESTRIES_LOCAL_LLM_URL", "").strip()
    if not endpoint:
        endpoint = os.environ.get("LIVING_TAPESTRIES_ENTITY_LOOKUP_URL", "").strip()
    if not endpoint:
        return None
    payload = json.dumps({
        "instruction": "Identify whether this capitalized term is a named person, creature, deity, place, or title. If so, provide a short spoiler-free role intro of at most six words and a pronunciation. Return JSON only.",
        "name": name,
        "context": context,
    }).encode("utf-8")
    try:
        request = Request(endpoint, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=8) as response:
            result = json.loads(response.read().decode("utf-8"))
        if isinstance(result, dict) and result.get("is_proper_name"):
            return {k: str(result[k]) for k in ("name", "intro", "pronunciation") if k in result}
    except Exception:
        return None
    return None


def audit_text(text: str, reviewed_entities: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Resolve likely names; accept only explicit episode-specific reviewer decisions."""
    reviewed: dict[str, dict[str, str]] = {}
    for item in reviewed_entities or []:
        if not isinstance(item, dict) or str(item.get("status", "")).upper() != "PASS":
            continue
        names = [item.get("name", ""), *(item.get("aliases", []) if isinstance(item.get("aliases"), list) else [])]
        for value in names:
            key = re.sub(r"\s+", " ", str(value).strip().casefold())
            key = re.sub(r"['’]s$", "", key)
            if key:
                reviewed[key] = item
    findings: list[dict[str, str]] = []
    for candidate in find_name_candidates(text):
        normalized = re.sub(r"['’]s$", "", candidate, flags=re.IGNORECASE)
        reviewed_key = re.sub(r"\s+", " ", normalized.strip().casefold())
        if reviewed_key in reviewed:
            continue
        match = re.search(rf"\b{re.escape(candidate)}\b", text, re.IGNORECASE)
        left = text.rfind(".", 0, match.start()) + 1 if match else 0
        right = text.find(".", match.end()) if match else -1
        context = text[left:(len(text) if right < 0 else right + 1)].strip()
        findings.append({"name": candidate, "context": context, "reason": "missing episode-specific entity-review decision"})
    return findings


# Expansion-schema name discovery.  Keep this after the legacy function so
# older episode behavior remains intact while unlisted names are still sent
# through the resolver instead of requiring manual catalog insertion.
_legacy_find_name_candidates = find_name_candidates


def find_name_candidates_expanded(text: str) -> list[str]:
    candidates = _legacy_find_name_candidates(text)
    patterns = (
        r"\b(?:Lord|Lady|General|King|Queen|Prince|Princess|Official|Captain)\s+([A-Z][\w’'-]{2,}(?:\s+[A-Z][\w’'-]{2,}){0,2})",
        r"\b(?:attacked|challenged|followed|carried|ordered|met|killed|seized|married|named|called)\s+([A-Z][\w’'-]{2,}(?:\s+[A-Z][\w’'-]{2,}){0,2})",
        r"(?<![.!?])\b([A-Z][\w’'-]{2,}(?:\s+[A-Z][\w’'-]{2,}){1,2})\b",
        r"(?<![.!?])\b([A-Z][\w’'-]{2,})\b",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            candidate = match.group(1).strip("'\"")
            if candidate not in COMMON_NON_NAMES and candidate.casefold() not in {x.casefold() for x in candidates}:
                candidates.append(candidate)
    # Keep complete multi-token names and do not also emit their pieces as
    # separate candidates. This lets the reviewer decide each full entity
    # without episode names being embedded in global code or a fixed catalog.
    multiword_parts = [candidate.casefold().split() for candidate in candidates if len(candidate.split()) > 1]
    candidates = [
        candidate for candidate in candidates
        if len(candidate.split()) > 1 or not any(candidate.casefold() in parts for parts in multiword_parts)
    ]
    return list(dict.fromkeys(candidates))


find_name_candidates = find_name_candidates_expanded


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the pre-render likely-name resolution gate.")
    parser.add_argument("source", type=Path, help="authoritative episode JSON")
    args = parser.parse_args()
    source = json.loads(args.source.read_text(encoding="utf-8-sig"))
    text = " ".join(str(scene.get("caption", "")) for scene in source.get("scenes", []))
    findings = audit_text(text)
    print(json.dumps({"status": "FAIL" if findings else "PASS", "findings": findings}, ensure_ascii=False, indent=2))
    raise SystemExit(1 if findings else 0)

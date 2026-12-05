"""Prepare review payloads; side effects remain with existing MCP integrations."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

DEFAULT_PROFILE = Path(__file__).resolve().parents[1] / "distribution_profile.json"
FALLBACK_HASHTAGS = [
    "#LivingTapestries", "#StoryTok", "#FairyTales", "#DarkFairyTales", "#TapestryArt", "#IllustratedStories", "#VisualStorytelling", "#CinematicStorytelling", "#NarratedStories", "#ClassicLiterature", "#ClassicTales", "#LiteraryRetelling", "#LiteraryArt", "#WorldStories", "#TimelessStories", "#EmotionalStorytelling", "#NarrativeArt", "#VisualNarrative", "#DigitalStorytelling", "#Storytelling", "#ArtTok", "#BookTok", "#DramaTok", "#FairyTaleTok", "#HistoryTok", "#AIArt", "#AIGC", "#GenerativeArt", "#OilPainting", "#MuseumInspired", "#CulturalStories", "#HumanStories", "#MoralStories", "#GreatStories", "#FolkTales", "#ShortFilm", "#VerticalVideo", "#CreativeVideo", "#IndieCreator", "#ContentCreator", "#StoryOfTheDay", "#ClassicStories", "#LiteraryStories", "#VisualArt", "#ArtAndStory", "#StoryDriven", "#SceneByScene", "#NarrativeVideo", "#CinematicArt", "#HistoricalFiction", "#RetoldStories", "#WorldLiterature", "#HumanityInArt", "#StoryArchive", "#EpicStories", "#OriginalNarration", "#LivingTapestriesOriginal"
]

def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected an object in {path}")
    return value

def load_profile(path: str | Path = DEFAULT_PROFILE) -> dict[str, Any]:
    profile = load_json(path)
    if profile["content"]["hashtags"]["count"] != 57 or "#LivingTapestries" not in profile["content"]["hashtags"]["required"]:
        raise ValueError("Profile must require 57 hashtags including #LivingTapestries")
    return profile

def _words(value: Any) -> list[str]:
    if isinstance(value, str):
        return re.findall(r"[A-Za-z][A-Za-z0-9]+", value)
    if isinstance(value, dict):
        return [word for item in value.values() for word in _words(item)]
    if isinstance(value, list):
        return [word for item in value for word in _words(item)]
    return []

def _tag(words: list[str]) -> str:
    return "#" + "".join(word[:1].upper() + word[1:] for word in words)

def build_review_payload(source: dict[str, Any], video_sha256: str = "") -> dict[str, Any]:
    episode = int(source["episode_number"])
    title = str(source["title"]).strip()
    hook = str(source.get("opening_hook", "")).strip()
    if not hook.startswith("What if"):
        raise ValueError("Episode opening_hook must begin with 'What if'")
    caption = f"{hook}\n\n{title}\n\nLiving Tapestries | Episode {episode}"
    candidates = ["#LivingTapestries", f"#Episode{episode}"]
    title_words = _words(title)
    if title_words:
        candidates.append(_tag(title_words))
    for value in (source.get("genre"), source.get("civilization"), source.get("source_integrity")):
        words = _words(value)
        if words:
            candidates.append(_tag(words[:5]))
    candidates.extend(FALLBACK_HASHTAGS)
    hashtags: list[str] = []
    for candidate in candidates:
        if candidate not in hashtags:
            hashtags.append(candidate)
        if len(hashtags) == 57:
            break
    if len(hashtags) != 57:
        raise ValueError("Could not produce exactly 57 hashtags")
    digest = video_sha256 or "pending-drive-verification"
    return {"episode_number": episode, "story_title": title, "caption": caption, "hashtags": hashtags, "tiktok_status": "Awaiting approval", "idempotency_key": f"living-tapestries:episode:{episode}:delivery:{digest}"}

def notification_sent(episode_dir: str | Path, key: str) -> bool:
    marker = Path(episode_dir) / "distribution_notification.json"
    if not marker.exists():
        return False
    try:
        data = load_json(marker)
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    return data.get("status") == "sent" and data.get("idempotency_key") == key

def notification_marker(key: str, message_id: str = "") -> dict[str, str]:
    return {"status": "sent", "idempotency_key": key, "provider": "gmail", "message_id": message_id}

def build_video_delivery_email(source: dict[str, Any], drive_url: str, filename: str = "") -> dict[str, str]:
    """Build the mandatory Gmail handoff containing the verified Drive video URL."""
    url = str(drive_url).strip()
    if not url.startswith("https://drive.google.com/"):
        raise ValueError("A verified Google Drive URL is required for video delivery email")
    episode = int(source["episode_number"])
    title = str(source["title"]).strip()
    name_line = f"\nFilename: {filename}" if filename else ""
    return {
        "to": "indraxulix@gmail.com",
        "subject": f"Living Tapestries Episode {episode} video",
        "body": f"Episode {episode} is ready: {title}\n\n{url}{name_line}\n",
    }

def source_digest(source: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(source, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

"""Input-driven licensed music discovery and waveform-aware selection."""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _measure_audio(path: Path, ffmpeg: str = "ffmpeg") -> dict[str, float]:
    """Measure the actual waveform, rather than trusting catalog labels."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
        wav_path = Path(handle.name)
    try:
        subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)],
            check=True,
        )
        with wave.open(str(wav_path), "rb") as source:
            rate = source.getframerate()
            samples = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if not samples.size:
            raise ValueError(f"music file is empty: {path.name}")
        absolute = np.abs(samples)
        spectrum = np.abs(np.fft.rfft(samples[: min(samples.size, rate * 30)] * np.hanning(min(samples.size, rate * 30))))
        frequencies = np.fft.rfftfreq(len(spectrum) * 2 - 2 if len(spectrum) > 1 else 2, 1 / rate)
        centroid = float(np.sum(frequencies[:len(spectrum)] * spectrum) / max(np.sum(spectrum), 1e-9))
        rms = float(np.sqrt(np.mean(samples * samples)))
        quiet_ratio = float(np.mean(absolute < 0.002))
        low = float(np.percentile(absolute, 10))
        high = float(np.percentile(absolute, 95))
        return {
            "duration_seconds": round(samples.size / rate, 3),
            "rms": round(rms, 6),
            "peak": round(float(np.max(absolute)), 6),
            "spectral_centroid_hz": round(centroid, 2),
            "dynamic_range_db": round(20 * math.log10(max(high, 1e-6) / max(low, 1e-6)), 2),
            "quiet_ratio": round(quiet_ratio, 4),
        }
    finally:
        wav_path.unlink(missing_ok=True)


def _episode_text(spec: dict[str, Any]) -> str:
    audio = spec.get("audio", {}) if isinstance(spec.get("audio", {}), dict) else {}
    fit = audio.get("culture_period_fit", {}) if isinstance(audio.get("culture_period_fit", {}), dict) else {}
    scenes = spec.get("scenes", [])
    parts = [spec.get("title", ""), spec.get("civilization", ""), spec.get("historical_period", ""), audio.get("soundtrack_direction", "")]
    parts.extend(fit.values())
    for scene in scenes:
        if isinstance(scene, dict):
            parts.extend([scene.get("intended_emotion", ""), scene.get("music", {}).get("cue", "")])
    return " ".join(str(part) for part in parts).lower()


def _audio_fit(features: dict[str, float], text: str) -> tuple[float, dict[str, Any]]:
    dark = any(word in text for word in ("dark", "grief", "tragic", "dread", "fear", "death", "loss", "winter", "isolation"))
    bright = any(word in text for word in ("hope", "joy", "sunrise", "renewal", "celebration", "wonder", "liberation"))
    intense = any(word in text for word in ("battle", "war", "climax", "catastrophe", "fire", "destruction"))
    centroid = features["spectral_centroid_hz"]
    energy = features["rms"]
    score = 0.0
    if dark:
        score += max(0.0, 1.0 - min(centroid / 5000.0, 1.0))
    if bright:
        score += min(centroid / 5000.0, 1.0)
    if intense:
        score += min(energy / 0.12, 1.0)
    if not any((dark, bright, intense)):
        score += 0.5
    return score, {"dark_target": dark, "bright_target": bright, "intense_target": intense, "waveform_score": round(score, 4)}


def select_track(spec: dict[str, Any], repo_root: Path, used_titles: set[str] | None = None, excluded_titles: set[str] | None = None, ffmpeg: str = "ffmpeg") -> dict[str, Any]:
    catalog_path = repo_root / "audio" / "music_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    text = _episode_text(spec)
    used_titles = {title.casefold() for title in (used_titles or set())}
    excluded_titles = {title.casefold() for title in (excluded_titles or set())}
    candidates: list[dict[str, Any]] = []
    for item in catalog:
        path = repo_root / "audio" / "mixkit" / str(item["file"])
        if not path.is_file() or path.stat().st_size == 0:
            continue
        if item.get("commercial_use", True) is not True or item.get("attribution_required", False) is not False:
            continue
        if str(item["title"]).casefold() in excluded_titles:
            continue
        features = _measure_audio(path, ffmpeg)
        keyword_score = sum(1 for tag in item.get("tags", []) if str(tag).lower() in text)
        waveform_score, waveform_evidence = _audio_fit(features, text)
        reuse_penalty = 1.0 if str(item["title"]).casefold() in used_titles else 0.0
        candidates.append({**item, "path": path, "features": features, "keyword_score": keyword_score, "waveform_score": waveform_score, "reuse_penalty": reuse_penalty, "waveform_evidence": waveform_evidence})
    if not candidates:
        raise RuntimeError("no licensed music candidates with local audio evidence were discovered")
    selected = max(candidates, key=lambda item: item["keyword_score"] * 2.0 + item["waveform_score"] - item["reuse_penalty"])
    fit = spec.get("audio", {}).get("culture_period_fit", {})
    return {
        "profile": "auto_" + str(spec.get("slug", spec.get("title", "episode"))).lower().replace(" ", "_") + "_" + _sha256(selected["path"])[:8],
        "track": {
            **selected,
            "license_name": "Mixkit Stock Music Free License",
            "source_url": selected.get("url", ""),
        },
        "music_fit": {
            "culture": fit.get("culture", spec.get("civilization", "")),
            "period": fit.get("period_or_era", spec.get("historical_period", "")),
            "mood": fit.get("mood", spec.get("audio", {}).get("soundtrack_direction", "")),
            "instrumentation": fit.get("sound_palette", spec.get("audio", {}).get("soundtrack_direction", "")),
            "selection_basis": "Dynamic selection from authoritative episode input plus measured waveform features; no episode-number profile was used.",
            "selection_score": round(selected["keyword_score"] * 2.0 + selected["waveform_score"] - selected["reuse_penalty"], 4),
            "audio_assessment": selected["features"],
            "waveform_evidence": selected["waveform_evidence"],
        },
    }

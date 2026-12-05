from pathlib import Path

from batch_01.music_selector import select_track


def test_unseen_episode_selects_from_input_and_measures_audio():
    spec = {
        "episode_number": 999,
        "slug": "unseen-episode",
        "title": "The Ashes of a Forgotten Harbor",
        "civilization": "Unknown coastal culture",
        "historical_period": "Early medieval period",
        "audio": {
            "soundtrack_direction": "somber mysterious grief with restrained tension",
            "culture_period_fit": {
                "culture": "Unknown coastal culture",
                "period_or_era": "Early medieval period",
                "mood": "somber mysterious grief",
                "sound_palette": "sparse strings and low piano",
            },
        },
        "scenes": [{"intended_emotion": "grief and dread", "music": {"cue": "low mournful entrance", "instrumentation": "sparse strings"}}],
    }
    result = select_track(spec, Path(__file__).resolve().parents[1])
    assert result["profile"].startswith("auto_")
    assert result["track"]["path"].is_file()
    assert result["music_fit"]["audio_assessment"]["duration_seconds"] > 0


def test_reselection_can_exclude_failed_track():
    spec = {"slug": "reselection", "title": "A quiet grief", "audio": {"soundtrack_direction": "grief"}, "scenes": []}
    first = select_track(spec, Path(__file__).resolve().parents[1])
    second = select_track(spec, Path(__file__).resolve().parents[1], excluded_titles={first["track"]["title"]})
    assert second["track"]["title"] != first["track"]["title"]

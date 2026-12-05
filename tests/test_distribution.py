import json

from batch_01.distribution import build_review_payload, build_video_delivery_email, load_profile, notification_sent

def test_profile_requires_57_hashtags():
    profile = load_profile()
    assert profile["content"]["hashtags"]["count"] == 57
    assert "#LivingTapestries" in profile["content"]["hashtags"]["required"]

def test_payload_comes_from_episode_input():
    source = {"episode_number": 57, "title": "The Little Match Girl", "opening_hook": "What if warmth lasted only as long as a flame?", "genre": "Hans Christian Andersen fairy tale", "civilization": "European literary tradition", "source_integrity": {"primary_source_or_tradition": "The Little Match Girl, 1845"}}
    payload = build_review_payload(source, "abc123")
    assert payload["caption"].startswith("What if")
    assert "Episode 57" in payload["caption"]
    assert len(payload["hashtags"]) == 57
    assert len(set(payload["hashtags"])) == 57
    assert "#LivingTapestries" in payload["hashtags"]
    assert payload["idempotency_key"].endswith(":abc123")

def test_sent_marker_is_idempotent(tmp_path):
    key = "living-tapestries:episode:57:delivery:abc123"
    assert not notification_sent(tmp_path, key)
    (tmp_path / "distribution_notification.json").write_text(json.dumps({"status": "sent", "idempotency_key": key}), encoding="utf-8")
    assert notification_sent(tmp_path, key)

def test_video_delivery_email_contains_drive_url():
    source = {"episode_number": 58, "title": "The Nightingale"}
    email = build_video_delivery_email(source, "https://drive.google.com/file/d/abc/view", "episode58.mp4")
    assert email["to"] == "indraxulix@gmail.com"
    assert "https://drive.google.com/file/d/abc/view" in email["body"]

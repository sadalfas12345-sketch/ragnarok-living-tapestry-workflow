"""Fail-closed delivery gate for final video handoff."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

POLICY_PATH = Path(__file__).resolve().parents[1] / "production_feedback_gates.json"
POLICY = json.loads(POLICY_PATH.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def repository_worktree_fingerprint(repo_root: Path) -> str:
    """Hash the reviewed production state, excluding reports written by reviewers."""
    generated_reports = {"camera_pacing_review.json", "gate_compliance_review.json", "delivery_manifest.json", "distribution_notification.json"}
    status = subprocess.run(
        ["git", "-C", str(repo_root), "status", "--porcelain=v1", "--untracked-files=all"],
        check=True, capture_output=True, text=True,
    ).stdout
    stable_status = []
    for line in status.splitlines():
        path = line[3:].split(" -> ")[-1].strip().strip('"')
        if Path(path).name not in generated_reports:
            stable_status.append(line)
    diff = subprocess.run(
        [
            "git", "-C", str(repo_root), "diff", "--binary", "HEAD", "--", ".",
            ":(exclude,glob)**/camera_pacing_review.json",
            ":(exclude,glob)**/gate_compliance_review.json",
            ":(exclude,glob)**/delivery_manifest.json",
            ":(exclude,glob)**/distribution_notification.json",
        ],
        check=True, capture_output=True,
    ).stdout
    digest = hashlib.sha256("\n".join(stable_status).encode("utf-8") + diff)
    untracked = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "--others", "--exclude-standard", "-z"],
        check=True, capture_output=True,
    ).stdout
    for raw_path in untracked.split(b"\0"):
        if not raw_path:
            continue
        rel_path = Path(raw_path.decode("utf-8", errors="surrogateescape"))
        if rel_path.name in generated_reports:
            continue
        path = repo_root / rel_path
        if path.is_file():
            digest.update(str(rel_path).encode("utf-8", errors="surrogateescape"))
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
    return digest.hexdigest()


def validate(epdir: Path, drive_url: str | None = None, drive_name: str | None = None, drive_sha256: str | None = None, drive_access: str | None = None, allow_delivery_phase: bool = False) -> dict:
    video = epdir / "final_vertical_1080x1920.mp4"
    srt = epdir / "Captions_final.srt"
    qa_path = epdir / "qa_report.json"
    visual_path = epdir / "visual_gates_audit" / "visual_gates_report.json"
    lifecycle_path = epdir / "lifecycle_status.json"
    camera_review_path = epdir / str(POLICY.get("camera_pacing_review", {}).get("report_file", "camera_pacing_review.json"))
    compliance_review_path = epdir / str(POLICY.get("overall_gate_compliance_review", {}).get("report_file", "gate_compliance_review.json"))
    delivery_policy = POLICY.get("delivery_integrity", {})
    notification_path = epdir / str(delivery_policy.get("email_handoff_report", "distribution_notification.json"))
    source_path = epdir / "source.json"
    timeline_path = epdir / "timeline.json"
    errors: list[str] = []

    required_paths = (video, srt, qa_path, visual_path, lifecycle_path, source_path, timeline_path, camera_review_path, compliance_review_path)
    if delivery_policy.get("require_email_handoff", True):
        required_paths = required_paths + (notification_path,)
    for path in required_paths:
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"missing delivery artifact: {path.name}")

    def read_json(path: Path, label: str) -> dict:
        if not path.is_file() or path.stat().st_size == 0:
            return {}
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"{label} is unreadable: {exc}")
            return {}
        if not isinstance(value, dict):
            errors.append(f"{label} is not a JSON object")
            return {}
        return value

    qa = read_json(qa_path, "timing QA")
    visual = read_json(visual_path, "visual gates report")
    lifecycle = read_json(lifecycle_path, "lifecycle status")
    camera_review = read_json(camera_review_path, "camera pacing agent review")
    compliance_review = read_json(compliance_review_path, "overall gate-compliance agent review")
    notification = read_json(notification_path, "email distribution notification") if delivery_policy.get("require_email_handoff", True) else {}
    source = read_json(source_path, "episode source")
    timeline = read_json(timeline_path, "episode timeline")
    local_hash = sha256(video) if video.exists() else None
    source_hash = sha256(source_path) if source_path.exists() else None
    timeline_hash = sha256(timeline_path) if timeline_path.exists() else None
    script_captions = "\n".join(str(scene.get("caption", "")) for scene in source.get("scenes", []))
    script_hash = hashlib.sha256(script_captions.encode("utf-8")).hexdigest() if script_captions else None
    try:
        repo_root = epdir.resolve().parents[2]
        commit_sha = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        worktree_sha = repository_worktree_fingerprint(repo_root)
    except Exception:
        commit_sha = ""
        worktree_sha = ""
    camera_review_policy = POLICY.get("camera_pacing_review", {})
    if camera_review_policy.get("enabled", True):
        for field in camera_review_policy.get("required_fields", []):
            if field not in camera_review:
                errors.append(f"camera pacing review is missing required field {field}")
        if camera_review.get("reviewer_role") != camera_review_policy.get("reviewer_role", "camera_pacing_agent"):
            errors.append("camera pacing review is missing the designated independent reviewer role")
        if camera_review.get("status") != camera_review_policy.get("required_status", "PASS"):
            errors.append("camera pacing agent did not PASS the final rendered movement")
        if camera_review.get("video_sha256") != local_hash or camera_review.get("timeline_sha256") != timeline_hash:
            errors.append("camera pacing review is stale for the current video or timeline")
        if camera_review.get("repository_commit_sha") != commit_sha:
            errors.append("camera pacing review is stale for the current repository commit")
        if camera_review.get("repository_worktree_sha256") != worktree_sha:
            errors.append("camera pacing review is stale for the current repository worktree")
        if camera_review.get("opening_motion_verdict") != "PASS":
            errors.append("camera pacing review lacks a passing opening-motion verdict")
        if camera_review.get("cross_scene_verdict") != "PASS":
            errors.append("camera pacing review lacks a passing cross-scene verdict")
        scene_metrics = camera_review.get("scene_metrics", [])
        if not isinstance(scene_metrics, list):
            scene_metrics = []
        reviewed_scenes = {str(item.get("scene_id", item.get("scene", ""))): item for item in scene_metrics if isinstance(item, dict)}
        expected_scenes = {str(scene.get("id", "")) for scene in timeline.get("scenes", [])}
        if not expected_scenes or set(reviewed_scenes) != expected_scenes:
            errors.append("camera pacing review does not cover every timeline scene")
        for scene_id, item in reviewed_scenes.items():
            evidence = item.get("evidence", item.get("evidence_frames", []))
            try:
                speed = float(item.get("normalized_speed_per_second", 0))
            except (TypeError, ValueError):
                speed = 0
            max_speed = float(POLICY.get("camera", {}).get("max_normalized_travel_per_second", 0.078))
            if item.get("status") != "PASS":
                errors.append(f"camera pacing review failed scene {scene_id}")
            if not isinstance(evidence, list) or len(evidence) < 3:
                errors.append(f"camera pacing review lacks three timestamp/frame evidence points for {scene_id}")
            if speed <= 0 or speed > max_speed:
                errors.append(f"camera pacing review has missing or out-of-policy measured speed for {scene_id}")
    compliance_policy = POLICY.get("overall_gate_compliance_review", {})
    if compliance_policy.get("enabled", True):
        if compliance_review.get("reviewer_role") != compliance_policy.get("reviewer_role", "overall_gate_compliance_agent"):
            errors.append("overall gate-compliance review is missing the designated independent reviewer role")
        if compliance_review.get("status") != compliance_policy.get("report_status", "PASS"):
            errors.append("overall gate-compliance agent did not PASS")
        expected_hashes = {
            "source_sha256": source_hash,
            "script_sha256": script_hash,
            "video_sha256": local_hash,
            "repository_commit_sha": commit_sha,
            "repository_worktree_sha256": worktree_sha,
        }
        for field, expected in expected_hashes.items():
            if not expected or compliance_review.get(field) != expected:
                errors.append(f"overall gate-compliance review has stale or missing {field}")
        if compliance_policy.get("require_working_tree_reviewed", True) and compliance_review.get("working_tree_reviewed") is not True:
            errors.append("overall gate-compliance reviewer did not attest to reviewing the working tree")
        gate_checks = compliance_review.get("gate_checks", {})
        for domain in compliance_policy.get("required_gate_domains", []):
            item = gate_checks.get(domain) if isinstance(gate_checks, dict) else None
            evidence = item.get("evidence") if isinstance(item, dict) else None
            if not isinstance(item, dict) or item.get("status") != "PASS" or not isinstance(evidence, list) or not evidence or any(not isinstance(ref, str) or not ref.strip() for ref in evidence):
                errors.append(f"overall gate-compliance review lacks PASS evidence for {domain}")
    if qa.get("status") != "PASS":
        errors.append("timing QA is not PASS")
    if visual.get("status") != "PASS":
        errors.append("visual gates are not PASS")
    lifecycle_ok = lifecycle.get("status") == "complete" or (allow_delivery_phase and lifecycle.get("phase") == "delivery" and lifecycle.get("status") == "running")
    if not lifecycle_ok:
        errors.append("lifecycle is not complete")
    if not drive_url or not re.match(r"^https://drive\.google\.com/", drive_url):
        errors.append("Drive URL is missing")
    if not drive_name:
        errors.append("uploaded Drive filename is missing")
    render_id = local_hash[:12] if local_hash else None
    expected_drive_name = f"{video.stem}_{render_id}{video.suffix}" if render_id else None
    if drive_name and render_id:
        # Descriptive filenames are allowed, but the short render hash must
        # remain in the filename so an older upload cannot be mistaken for
        # the current render.
        hash_marker = re.search(rf"(?i)(?:^|[_-]){re.escape(render_id)}(?:[_\.-]|$)", drive_name)
        if not hash_marker or not drive_name.lower().endswith(video.suffix.lower()):
            errors.append(f"Drive filename does not identify this render hash: {drive_name} must contain {render_id}")
    if not drive_sha256 or not re.fullmatch(r"[0-9a-fA-F]{64}", drive_sha256):
        errors.append("uploaded Drive SHA-256 is missing")
    elif local_hash != drive_sha256.lower():
        errors.append("uploaded Drive SHA-256 does not match the final local MP4")
    required_drive_access = "ANYONE_WITH_LINK"
    if drive_access != required_drive_access:
        errors.append(f"Drive link access must be explicitly verified as {required_drive_access}")
    if delivery_policy.get("require_email_handoff", True):
        if notification.get("status") != "SENT":
            errors.append("email distribution notification is not marked SENT")
        if notification.get("recipient") != delivery_policy.get("email_handoff_recipient", "indraxulix@gmail.com"):
            errors.append("email distribution notification recipient is incorrect")
        if notification.get("drive_url") != drive_url:
            errors.append("email distribution notification does not contain the verified Drive URL")
        if not str(notification.get("message_id", "")).strip():
            errors.append("email distribution notification is missing the sent message ID")

    manifest = {
        "status": "PASS" if not errors else "FAIL",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "video": video.name,
        "video_sha256": local_hash,
        "render_id": render_id,
        "expected_drive_filename": expected_drive_name,
        "srt": srt.name,
        "qa": qa_path.name,
        "visual_gates": visual_path.name,
        "camera_pacing_review": camera_review_path.name,
        "gate_compliance_review": compliance_review_path.name,
        "lifecycle": lifecycle_path.name,
        "drive_url": drive_url,
        "drive_filename": drive_name,
        "drive_sha256": drive_sha256,
        "drive_access": drive_access,
        "required_drive_access": required_drive_access,
        "errors": errors,
    }
    (epdir / "delivery_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode-dir", required=True)
    parser.add_argument("--drive-url")
    parser.add_argument("--drive-name")
    parser.add_argument("--drive-sha256")
    parser.add_argument("--drive-access", choices=["ANYONE_WITH_LINK"], help="Verified Drive link permission")
    parser.add_argument("--allow-delivery-phase", action="store_true")
    args = parser.parse_args()
    result = validate(Path(args.episode_dir), args.drive_url, args.drive_name, args.drive_sha256, args.drive_access, args.allow_delivery_phase)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

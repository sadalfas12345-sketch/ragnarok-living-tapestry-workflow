# Reusable illustrated-story workflow

This project is a reusable vertical story pipeline. Replace the scene assets and story text, regenerate sentence-level narration, then run:

```powershell
python compose_timeline_v2.py
python build_srt_from_timeline.py
python render_from_timeline.py
python mix_from_timeline.py
powershell -ExecutionPolicy Bypass -File qa_gates.ps1
```

`timeline.json` is the only timing authority. It is derived from measured narration audio and contains phrase timings, scene boundaries, intentional pauses, caption timings, music cues, SFX cues, and total runtime. Do not maintain parallel scene-duration or caption timestamp arrays.

The QA gates fail on timeline/runtime mismatch, overlapping captions, captions that disagree with the timeline, missing narration, or a failed sampled caption audit. Human playback review is still required when available.

The soundtrack builder keeps narration, music, and SFX as separate stems, applies narration-driven ducking, and checks loudness and peaks with FFmpeg. Music sources and license evidence belong in `music_sources.json`.

## Required independent reviewers before delivery

For every episode, spawn two separate, read-only sub-agents after the render and automated visual/audio checks:

1. **camera_pacing_agent** inspects the encoded video and timeline for every scene. It checks motion at the opening, through the body, and at the end; verifies a smooth, steady pace within and across scenes; and records measured scene speeds and frame/time evidence in `camera_pacing_review.json`. It does not edit the render.
2. **overall_gate_compliance_agent** audits every enabled production gate against the actual source, rendered MP4, reports, license records, and current repository state. It must inspect evidence rather than repeat existing PASS labels, and writes `gate_compliance_review.json`. It does not edit production files.

Run the batch runner with `--stage qa`, spawn both agents, then upload and finish with `--stage deliver` plus the Drive URL, filename, SHA-256, and `--drive-access ANYONE_WITH_LINK`. Set the uploaded file's General access to Anyone with the link and Viewer, then verify that permission. Both reports are hard delivery requirements. The delivery validator rejects absent, failed, incomplete, stale, or non-public Drive evidence. Reports bind to the episode source, caption script, timeline/video, repository commit, and working-tree fingerprint. The overall reviewer checks dynamic entity discovery and first-use character role intros, culture/period-specific music fit and free-use licensing, camera pacing, artwork/anatomy, story and wording, audio/timing, and no-padding rules. Missing evidence means FAIL.

## Distribution and approval handoff

After QA and independent review pass, deliver the finished video to Google
Drive and verify accessibility, completeness, and hash match. Use
`distribution_profile.json` and the actual episode production input JSON to
prepare exactly 57 hashtags. Send one Gmail notification to
`indraxulix@gmail.com` with the episode, title, Drive URL, duration, QA result,
proposed TikTok text, and `Awaiting approval` status. Record the idempotency
marker only after Gmail reports success.

Then stop for explicit user approval. The review package must show
`@toxicmeterdotcom`, Direct Publish, public visibility, AI-generated-content
label, comments/Duet/Stitch where permitted, Asia/Jakarta timezone, and required
TikTok consent declarations. Do not upload, submit, schedule, or publish through
ToxicMeter before approval. Use the existing ToxicMeter MCP skill only.

## Gate execution types

Every enabled hard gate fails closed. “Deterministic” means code applies fixed rules; “agentic” means a reviewer supplies the judgment and code validates its evidence; “hybrid” requires both. The current policy maps as follows:

- **Deterministic (12 entries):** `failure_prevention_gates`, `continuation_policy`, `scenes.story_specificity_gate`, `artwork.major_religious_imagery_gate`, `artwork.anti_cartoon_gate`, `line_artifact_review`, `multi_agent_review` (report completeness), `multi_agent_review.procedural_pipeline_audit`, `multi_agent_review.name_spelling_agent`, `multi_agent_review.adversarial_render_review`, `multi_agent_review.line_artifact_agent`, and `proper_name_pronunciation_gate`.
- **Agentic (5 entries):** `wording_review.plainspoken_language_gate`, `wording_review.grammar_agreement_gate`, `wording_review.motivation_gate`, `multi_agent_review.wording_agent`, and `anatomy_review`.
- **Hybrid (10 entries):** `scenes.audience_emotion_gate`, `codex_script_sanity_review`, `wording_review.natural_speech_gate`, `wording_review.semantic_repetition_gate`, `multi_agent_review.natural_speech_review`, `entity_resolution`, `music`, `character_intros`, `overall_gate_compliance_review`, and `camera_pacing_review`.

The multi-agent wrapper deterministically blocks missing reports; the reviewers it requires make agentic judgments. The overall compliance reviewer makes an independent judgment; the delivery validator deterministically enforces its evidence and hash bindings.

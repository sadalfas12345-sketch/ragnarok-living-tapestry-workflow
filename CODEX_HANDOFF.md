# Codex end-to-end handoff

This file is the canonical operating brief for any Codex session working on
this repository. The latest GitHub commit containing this file is the source
of truth. Do not infer missing requirements from an older chat session.

## Required execution order

1. Read `README.md`, `WORKFLOW.md`, `production_feedback_gates.json`, and the
   episode production input JSON.
2. Preserve the existing input schema and run the production pipeline.
3. Run the full QA stage. This includes narration, wording, grammar, natural
   speech, story specificity, entity resolution, character introductions,
   camera pacing, artwork/anatomy, music culture/period/mood fit, music licensing,
   captions, audio, timing, visual gates, and delivery integrity.
4. Spawn the two required read-only reviewers and require both reports to PASS:
   `camera_pacing_review.json` and `gate_compliance_review.json`.
5. Upload the finished MP4 through the existing Google Drive integration.
   Verify accessibility, completeness, filename, duration, and SHA-256.
6. Prepare the caption and exactly 57 hashtags from the actual episode input
   JSON using `batch_01/distribution.py` and `distribution_profile.json`.
7. Send exactly one Gmail review notification to `indraxulix@gmail.com`.
   Write `distribution_notification.json` only after Gmail confirms success.
8. Present the TikTok review package and stop. It must show the caption,
   hashtags, `@toxicmeterdotcom`, Direct Publish, `PUBLIC_TO_EVERYONE`, the
   AI-generated-content label, comments/Duet/Stitch where permitted, Asia/Jakarta,
   and the required TikTok consent declarations.
9. Wait for explicit user approval. Before approval, do not upload, submit,
   schedule, or publish anything through ToxicMeter.
10. After approval, use only the existing ToxicMeter MCP publishing skill.
    Verify the connected account first, prevent duplicate submissions, and
    confirm the final publication status.

## Canonical commands

For episode `N`, run:

```powershell
python -m batch_01.batch_runner --episode N --stage qa
python -m batch_01.batch_runner --episode N --stage deliver `
  --drive-url "<verified Drive URL>" `
  --drive-name "<verified Drive filename>" `
  --drive-sha256 "<verified MP4 SHA-256>"
```

The `deliver` command is allowed only after QA and both independent reviewer
reports pass. A failure stops the handoff. TikTok approval is a separate,
explicit gate and is never implied by a successful Drive delivery.

## Commit and recovery rule

Make one GitHub commit containing the complete requested change. Report that
GitHub commit hash to the user. If a later session needs to recover, use the
previous GitHub commit; do not reconstruct behavior from uncommitted files.

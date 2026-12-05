# Living Tapestries: 30-episode batch 01

## Batch registry

Batch 02 contains Episodes 31–60. Its authoritative package is
'batch_01/source/living_tapestries_30_new_episodes.json', registered at
'batch_02/source/manifest.json'. Always resolve the next episode by
'episode_number' from that package before checking local materialized files.

Each episode JSON is a fully distinct story outline with six original narrated scenes, scene-specific visual prompts, a coherent style-board generation prompt, camera movement, a culturally differentiated sound palette, licensing guidance, and source-integrity notes.

## Pipeline
1. Review every episode’s source-integrity classification. Historical mysteries must not be presented as solved.
2. Generate `references/style_board.png` from `image_reference.style_board_prompt` (NOT included: the JSON specifies it).

Regional style reuse: Indian mythology and folklore may reuse the Nala and Damayanti direction: Rajput miniature illuminated folio, forest greens, pink sandstone palaces, and golden patterns. This is an approved reuse option, not a mandatory style. Historically grounded Indian stories must instead use a culture- and period-relevant visual direction based on their authoritative JSON and historical review.
3. Generate 6 coherent vertical panels `assets/P01.png` to `assets/P06.png` using the story’s scene `image_prompt`.
4. Generate sentence narration **from `scenes[].caption` only**; do not read divergent `audio/Sxx.txt`.
5. Adapt `compose_timeline_v2.py` from Ragnarök so the time authority is final narration WAV; respect `pause_after_seconds_hint`, then derive visual scene and caption timings. DO NOT reuse the stale `start/end/duration_seconds` from the legacy Ragnarök config.
6. Use word-level alignment for short readable captions.
7. Render deterministic Ken Burns/camera motion; compose music and SFX with ducking driven by actual narration; check commercial licenses.
8. QA the actual rendered video: script coverage, scene/caption synchronization, silent beats, image quality, sound masking, full playback.

## Caveats
- `image_reference.status=GENERATE_BEFORE_RENDER` means the story JSON supplies an art-direction prompt, **not an existing photograph or generated style-board file**. Never mark this input complete until the style board exists.
- The story text is original paraphrase, not verbatim copyrighted translation.
- This package is editorial/production-ready JSON, not proof that the visual assets were produced or that all fact checks passed.
- The current Ragnarök repo does not natively support all added scene fields and requires the adapter described above.

## Mandatory independent gate reviewers (every episode)

After rendering and automated visual/audio checks, the orchestrator must spawn two separate read-only sub-agents:

- `camera_pacing_agent`: inspect the actual encoded MP4 and timeline across every scene; check opening motion, full-scene steadiness, speed changes, transitions, and cross-scene consistency. Write `camera_pacing_review.json` with video/timeline/commit hashes, per-scene measured speeds, timestamps or frame references, findings, and PASS/FAIL.
- `overall_gate_compliance_agent`: perform a final evidence checklist over the current specialist gate reports and repository state. Confirm each report is current, PASS, complete for its required scenes/entities, and backed by existing evidence with matching hashes. Do not rerun specialist analyses or replay/resample the full video when their reports are current; inspect raw artifacts only to resolve missing, stale, or contradictory evidence. Write `gate_compliance_review.json` with matching source/script/video/commit/worktree hashes and a PASS/FAIL plus evidence for every required gate domain. Do not edit production artifacts.

Run `python -m batch_01.batch_runner --episode N --stage qa`, then spawn both agents before upload. After their reports PASS, upload the file with Google Drive access set to Anyone with the link and Viewer, verify that access, and run `python -m batch_01.batch_runner --episode N --stage deliver --drive-url URL --drive-name NAME --drive-sha256 SHA256 --drive-access ANYONE_WITH_LINK`. Missing reports, stale hashes, non-public Drive access, any non-PASS domain, missing evidence, or a report that does not cover every scene/gate blocks delivery. The Python delivery validator enforces the report schema and hash bindings; the orchestrator is responsible for spawning the independent agents.

After Drive upload, verify the returned file metadata and URL. Sending the verified video URL to `indraxulix@gmail.com` is mandatory for every successful video delivery, not optional review notification. Build the message with `build_video_delivery_email` in `batch_01.distribution`, send it through the Gmail integration, and write `distribution_notification.json` only after Gmail confirms success. The email must contain the Drive video URL and final filename. A commit summary email is separate and never substitutes for the video-link email.

Character-intro review is episode-dynamic: inspect all names from the current story, classify the names and false-positive candidates in `entity_resolution_review.entities`, and give every character a short role intro. The runner uses only this episode-reviewed data. No fixed character-name intro lexicon may satisfy the gate.

Music must include a free-use license source and an episode-level `audio.culture_period_fit` record naming the culture, period/era, mood, sound palette, and fit rationale. Vibe-based selection is allowed; claims of historical authenticity require source evidence.

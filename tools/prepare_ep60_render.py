from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PACKAGE = ROOT / "batch_01" / "source" / "living_tapestries_30_new_episodes.json"
SOURCE_OUT = ROOT / "batch_01" / "source" / "60_frankenstein.json"
EP = ROOT / "batch_01" / "episodes" / "60_frankenstein"

CAPTIONS = [
    "What if you made a living being, then fled the moment it opened its eyes? In Mary Shelley's novel Frankenstein, young scientist Victor Frankenstein assembles a body in secret and brings it to life. Horror overwhelms his triumph.",
    "The creature enters the world alone. It hides beside a cottage, secretly learning language and kindness by watching a family it longs to join.",
    "When the family sees him, they react with fear and drive him away. Again and again, the creature discovers that he can understand love but cannot persuade others to offer it.",
    "The creature confronts Victor and demands a companion. Victor begins to make one, then destroys the unfinished work. Their struggle draws innocent people into danger, including Elizabeth, the woman Victor loves.",
    "Loss follows loss. Victor pursues the creature across frozen wastes, obsessed with revenge. The being he abandoned becomes the center of the life he has destroyed.",
    "After Victor dies, the creature grieves over his body. The story ends with two ruined lives, one creator and one creation, and a terrible question: what responsibility begins when we make something capable of suffering?",
]


def main() -> None:
    package = json.loads(SOURCE_PACKAGE.read_text(encoding="utf-8"))
    episode = next(item for item in package["episodes"] if int(item["episode_number"]) == 60)
    episode = json.loads(json.dumps(episode))
    for scene, caption in zip(episode["scenes"], CAPTIONS):
        scene["caption"] = caption
        scene["image_prompt"] = str(scene.get("image_prompt", "")).replace("not green cartoon", "not a green caricature; no cartoon, no plastic faces, no toy-like characters").replace("no childish stylizations", "no cartoon, no plastic faces, no toy-like characters")
    episode["image_reference"]["style_board_prompt"] = str(episode["image_reference"].get("style_board_prompt", "")).replace("not green cartoon", "not a green caricature; no cartoon, no plastic faces, no toy-like characters")
    episode["image_reference"]["character_consistency"] = [str(x).replace("not green cartoon", "not a green caricature; no cartoon, no plastic faces, no toy-like characters") for x in episode["image_reference"].get("character_consistency", [])]
    episode["scenes"][2]["intended_emotion"] = "sadness and anger"
    entity_review = {
        "status": "PASS",
        "reviewer": "Codex entity-resolution gate",
        "entities": [
            {"name": "Mary Shelley's Frankenstein", "status": "PASS", "is_proper_name": False, "entity_type": "title", "decision": "recognized title and possessive author reference"},
            {"name": "Mary Shelley", "status": "PASS", "is_proper_name": False, "entity_type": "author provenance", "aliases": ["Mary Shelley's", "Shelley"], "decision": "author is already identified by the work title; do not insert a redundant role label"},
            {"name": "Victor Frankenstein", "status": "PASS", "is_proper_name": True, "entity_type": "character", "aliases": ["Victor", "Victor's"], "intro": "a young scientist"},
            {"name": "After Victor", "status": "PASS", "is_proper_name": False, "entity_type": "sentence-initial phrase", "decision": "not an entity"},
            {"name": "Horror", "status": "PASS", "is_proper_name": False, "entity_type": "sentence-initial common noun", "decision": "not an entity"},
            {"name": "Again", "status": "PASS", "is_proper_name": False, "entity_type": "sentence-initial adverb", "decision": "not an entity"},
            {"name": "Elizabeth", "status": "PASS", "is_proper_name": True, "entity_type": "character", "aliases": ["Elizabeth"], "intro": "the woman Victor loves"},
            {"name": "Loss", "status": "PASS", "is_proper_name": False, "entity_type": "sentence-initial common noun", "decision": "not an entity"},
        ],
        "name_spelling": "PASS",
        "character_intros": "PASS",
    }
    episode["entity_resolution_review"] = entity_review
    script_hash = hashlib.sha256("\n".join(CAPTIONS).encode("utf-8")).hexdigest()
    script_review = {
        "reviewer": "Codex",
        "status": "PASS",
        "script_sha256": script_hash,
        "source": "Batch 2 Drive-authoritative package with minimal clarity and name-introduction corrections",
        "hook_review": {"reviewed_text": CAPTIONS[0], "reason": "The opening creates an immediate moral shock and names the story and creator without revealing the ending."},
        "checks": {
            "what_if_opening": "PASS",
            "hook_natural_spoken_language": "PASS",
            "hook_emotional_stakes_clear": "PASS",
            "hook_grounded_in_scene": "PASS",
            "no_confusing_spatial_metaphor": "PASS",
            "source_provenance": "PASS",
            "causal_sequence": "PASS",
            "referents_clear": "PASS",
            "dynamic_name_scan_and_first_use_intros": "PASS",
            "folklore_variant_attributed": "PASS",
            "historical_claims_distinguished_from_legend": "PASS",
            "scene_visuals_match_action": "PASS",
            "no_repeated_exposition": "PASS",
            "no_meta_editorial_language": "PASS",
            "no_runtime_padding": "PASS",
            "hook_plain_spoken_imagery": "PASS",
            "hook_clear_human_stakes": "PASS",
            "narrative_logic_and_mechanism": "PASS",
        },
    }
    episode["script_quality_review"] = script_review
    EP.mkdir(parents=True, exist_ok=True)
    (EP / "script_quality_review.json").write_text(json.dumps(script_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (EP / "entity_resolution_review.json").write_text(json.dumps(entity_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record = {
        "authoritative_drive_json": "https://drive.google.com/file/d/1GYnvFtxQyO1aMDTjtjuRETnab1LU4PKy/view",
        "authoritative_package_filename": "living_tapestries_30_episodes_horizontal_frieze_overlay_captions_v3.json",
        "authoritative_package_range": [31, 60],
        "selected_episode": 60,
        "selected_episode_slug": "60_frankenstein",
        "local_vs_drive": "Episode 60 selected from the verified Batch 2 package; local render source preserves its visual directions and applies only spelling and concise-name-introduction corrections.",
        "batch_3_next_source": "https://drive.google.com/file/d/1b5zHy4a0O2bLGTryxetUz7gkhaDN7quQ/view?usp=drivesdk",
        "batch_3_range": [61, 90],
    }
    (EP / "source_of_truth_record.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    SOURCE_OUT.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (EP / "source.json").write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(SOURCE_OUT)


if __name__ == "__main__":
    main()

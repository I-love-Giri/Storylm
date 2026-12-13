import json
from typing import Optional

from config import lang_gemini_flash_model
from lang_models import LangModel
from story_schemas import VoiceDirectorOutput

VOICE_FIELDS = (
    "voice_style",
    "pitch",
    "speed",
    "energy",
    "breathiness",
)

BATCH_SIZE = 15


def direct_voices(
    narration_script: dict,
    model: Optional[LangModel] = None,
) -> dict:
    """Convert emotion-annotated scenes into TTS voice direction settings."""
    scenes = narration_script.get("scenes", [])

    if not scenes:
        raise ValueError("Narration script contains no scenes.")

    analyzed_scenes = []

    for start in range(0, len(scenes), BATCH_SIZE):
        batch = scenes[start : start + BATCH_SIZE]
        analyzed_batch = direct_batch(batch, start, model=model)
        analyzed_scenes.extend(analyzed_batch)

    return {"scenes": analyzed_scenes}


def direct_batch(
    scenes: list,
    start_index: int,
    model: Optional[LangModel] = None,
) -> list:
    """Generate voice performance directions for one batch of scenes."""
    active_model = model or lang_gemini_flash_model

    scenes_for_analysis = []
    for index, scene in enumerate(scenes):
        scenes_for_analysis.append(
            {
                "scene_index": start_index + index,
                "scene_type": scene["scene_type"],
                "speaker": scene["speaker"],
                "emotion": scene.get("emotion", "neutral"),
                "intensity": scene.get("intensity", 0.5),
                "pace": scene.get("pace", "normal"),
                "pause_after": scene.get("pause_after", 0.5),
            }
        )

    system_prompt = """
        You are a Voice Director for an AI audio story.

        Your job is to convert the emotion analysis of EACH scene
        into voice performance instructions for a TTS engine.

        IMPORTANT RULES:
        - Return exactly one voice direction for every scene.
        - Preserve every scene_index exactly as provided.
        - Do not remove or add scenes.
        - Do not rewrite the story text.
        - Do not modify the emotion, intensity, or pace.
        - Do not invent new emotions.
        - Match the voice direction to the emotion and intensity.
        - Consider whether the speaker is NARRATOR or a character.
        - Keep the voice direction consistent with the scene's context.

        Numeric constraints:
        - speed must be between 0.5 and 2.0
        - energy must be between 0 and 1
        - breathiness must be between 0 and 1

        The Emotion Analyzer is the source of truth.
    """

    human_prompt = """
        Provide voice directions for scenes {start_index} to {end_index}:

        {scenes_json}
    """

    result = active_model.generate_structured(
        system_prompt=system_prompt,
        human_prompt=human_prompt,
        args={
            "start_index": start_index,
            "end_index": start_index + len(scenes) - 1,
            "scenes_json": json.dumps(scenes_for_analysis, indent=2),
        },
        schema=VoiceDirectorOutput,
    )

    returned_scenes = result.model_dump().get("scenes", [])
    directions_by_index = {
        direction["scene_index"]: direction
        for direction in returned_scenes
        if isinstance(direction, dict) and "scene_index" in direction
    }

    batch_analyzed = []

    for index, scene in enumerate(scenes):
        actual_index = start_index + index
        direction = directions_by_index.get(actual_index, {})

        try:
            speed = max(0.5, min(2.0, float(direction.get("speed", 1.0))))
        except (ValueError, TypeError):
            speed = 1.0

        try:
            energy = max(0.0, min(1.0, float(direction.get("energy", 0.5))))
        except (ValueError, TypeError):
            energy = 0.5

        try:
            breathiness = max(0.0, min(1.0, float(direction.get("breathiness", 0.2))))
        except (ValueError, TypeError):
            breathiness = 0.2

        voice_settings = {
            "voice_style": direction.get("voice_style", "neutral"),
            "pitch": direction.get("pitch", "normal"),
            "speed": speed,
            "energy": energy,
            "breathiness": breathiness,
        }

        batch_analyzed.append(
            {
                **scene,
                **voice_settings,
            }
        )

    return batch_analyzed

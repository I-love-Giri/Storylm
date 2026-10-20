import json

from story_schemas import VOICE_DIRECTOR_SCHEMA

VOICE_FIELDS = (
    "voice_style",
    "pitch",
    "speed",
    "energy",
    "breathiness",
)


BATCH_SIZE = 15


def direct_voices(client, narration_script):
    scenes = narration_script.get("scenes", [])

    if not scenes:
        raise ValueError("Narration script contains no scenes.")

    analyzed_scenes = []

    for start in range(0, len(scenes), BATCH_SIZE):
        batch = scenes[start : start + BATCH_SIZE]
        analyzed_batch = direct_batch(client, batch, start)
        analyzed_scenes.extend(analyzed_batch)

    return {"scenes": analyzed_scenes}


def direct_batch(client, scenes, start_index):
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

    prompt = f"""
You are a Voice Director for an AI audio story.

Your job is to convert the emotion analysis of EACH scene
into voice performance instructions for a TTS engine.

IMPORTANT RULES:

- Return exactly one voice direction for every scene.
- Preserve every scene_index exactly as provided ({start_index} to {start_index + len(scenes) - 1}).
- Do not remove or add scenes.
- Do not rewrite the story text.
- Do not modify the emotion, intensity, or pace.
- Do not invent new emotions.
- Match the voice direction to the emotion and intensity.
- Consider whether the speaker is NARRATOR or a character.
- Keep the voice direction consistent with the scene's context.

For each scene, return:

- scene_index
- voice_style
- pitch
- speed
- energy
- breathiness

Numeric constraints:

- speed must be between 0.5 and 2.0
- energy must be between 0 and 1
- breathiness must be between 0 and 1

The Emotion Analyzer is the source of truth.

Scenes:

{json.dumps(scenes_for_analysis, indent=2)}
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": VOICE_DIRECTOR_SCHEMA,
        },
    )

    if not response.text:
        raise ValueError(f"Voice Director returned an empty response for batch starting at {start_index}.")

    try:
        voice_directions = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise ValueError("Voice Director returned invalid JSON.") from exc

    returned_scenes = voice_directions.get("scenes", []) if isinstance(voice_directions, dict) else []

    directions_by_index = {}
    for direction in returned_scenes:
        if isinstance(direction, dict) and "scene_index" in direction:
            directions_by_index[direction["scene_index"]] = direction

    batch_analyzed = []

    for index, scene in enumerate(scenes):
        actual_index = start_index + index
        direction = directions_by_index.get(actual_index, {})

        # Extract values with safe defaults if LLM omitted any field
        raw_speed = direction.get("speed", 1.0)
        try:
            speed = max(0.5, min(2.0, float(raw_speed)))
        except (ValueError, TypeError):
            speed = 1.0

        raw_energy = direction.get("energy", 0.5)
        try:
            energy = max(0.0, min(1.0, float(raw_energy)))
        except (ValueError, TypeError):
            energy = 0.5

        raw_breathiness = direction.get("breathiness", 0.2)
        try:
            breathiness = max(0.0, min(1.0, float(raw_breathiness)))
        except (ValueError, TypeError):
            breathiness = 0.2

        voice_style = direction.get("voice_style", "neutral")
        pitch = direction.get("pitch", "normal")

        voice_settings = {
            "voice_style": voice_style,
            "pitch": pitch,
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


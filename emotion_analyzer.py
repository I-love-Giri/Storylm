import json
from json_utils import extract_json
from story_schemas import EMOTION_SCHEMA

BATCH_SIZE = 15


def analyze_emotions(gemini_client, narration_script):
    scenes = narration_script.get("scenes", [])

    if not scenes:
        raise ValueError("Narration script contains no scenes.")

    analyzed_scenes = []

    for start in range(0, len(scenes), BATCH_SIZE):
        batch = scenes[start : start + BATCH_SIZE]

        analyzed_batch = analyze_batch(
            gemini_client,
            batch,
            start,
        )

        analyzed_scenes.extend(analyzed_batch)

    return {"scenes": analyzed_scenes}


def analyze_batch(gemini_client, scenes, start_index):
    scenes_text = []

    for index, scene in enumerate(scenes):
        actual_index = start_index + index

        scenes_text.append(f"""
SCENE {actual_index}

Scene type: {scene["scene_type"]}
Speaker: {scene["speaker"]}
Text: {scene["text"]}
""")

    prompt = f"""
You are an expert Emotion Analyzer for an AI audio story.

Analyze the emotional state of EACH scene below.

You MUST return exactly one emotion analysis
for every scene.

There are {len(scenes)} scenes in this batch.

{''.join(scenes_text)}

Rules:

- Return exactly one result for every scene.
- Preserve the scene order.
- Do not rewrite the scene text.
- Do not modify the scene text.
- Do not add events.
- Analyze only the emotion expressed or implied.
- Choose one dominant emotion per scene.
- Intensity must be between 0 and 1.
- Choose an appropriate speaking pace.
- Choose an appropriate pause after the scene.
"""

    response = gemini_client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": {
                "type": "ARRAY",
                "items": EMOTION_SCHEMA,
            },
        },
    )

    if not response.text:
        raise ValueError(
            f"Emotion Analyzer returned empty response "
            f"for batch starting at scene {start_index}."
        )

    emotions_data = extract_json(response.text)

    if isinstance(emotions_data, dict):
        emotions_data = emotions_data.get("scenes", emotions_data.get("emotions", []))

    if not isinstance(emotions_data, list):
        emotions_data = []

    valid_emotions = {"neutral", "joy", "sadness", "anger", "fear", "surprise", "disgust", "tension"}
    valid_paces = {"very_slow", "slow", "normal", "fast", "very_fast"}

    analyzed_scenes = []

    for index, scene in enumerate(scenes):
        emotion = emotions_data[index] if index < len(emotions_data) and isinstance(emotions_data[index], dict) else {}

        raw_emotion = str(emotion.get("emotion", "neutral")).lower()
        clean_emotion = raw_emotion if raw_emotion in valid_emotions else "neutral"

        try:
            intensity = max(0.0, min(1.0, float(emotion.get("intensity", 0.5))))
        except (ValueError, TypeError):
            intensity = 0.5

        raw_pace = str(emotion.get("pace", "normal")).lower()
        clean_pace = raw_pace if raw_pace in valid_paces else "normal"

        try:
            pause_after = max(0.0, min(3.0, float(emotion.get("pause_after", 0.5))))
        except (ValueError, TypeError):
            pause_after = 0.5

        analyzed_scenes.append(
            {
                **scene,
                "emotion": clean_emotion,
                "intensity": intensity,
                "pace": clean_pace,
                "pause_after": pause_after,
            }
        )

    return analyzed_scenes

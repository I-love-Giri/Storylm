from typing import Optional

from config import lang_gemini_flash_model
from lang_models import LangModel
from story_schemas import EmotionBatchOutput

BATCH_SIZE = 15

VALID_EMOTIONS = {
    "neutral",
    "joy",
    "sadness",
    "anger",
    "fear",
    "surprise",
    "disgust",
    "tension",
}
VALID_PACES = {"very_slow", "slow", "normal", "fast", "very_fast"}


def analyze_emotions(
    narration_script: dict,
    model: Optional[LangModel] = None,
) -> dict:
    """Annotate each narration scene with dominant emotion, intensity, pace, and pause."""
    scenes = narration_script.get("scenes", [])

    if not scenes:
        raise ValueError("Narration script contains no scenes.")

    analyzed_scenes = []

    for start in range(0, len(scenes), BATCH_SIZE):
        batch = scenes[start : start + BATCH_SIZE]
        analyzed_batch = analyze_batch(batch, start, model=model)
        analyzed_scenes.extend(analyzed_batch)

    return {"scenes": analyzed_scenes}


def analyze_batch(
    scenes: list,
    start_index: int,
    model: Optional[LangModel] = None,
) -> list:
    """Analyze emotions for one batch of narration scenes using LangChain."""
    active_model = model or lang_gemini_flash_model

    scenes_text = []
    for index, scene in enumerate(scenes):
        actual_index = start_index + index
        scenes_text.append(
            f"""
SCENE {actual_index}

Scene type: {scene["scene_type"]}
Speaker: {scene["speaker"]}
Text: {scene["text"]}
"""
        )

    system_prompt = """
        You are an expert Emotion Analyzer for an AI audio story.

        Analyze the emotional state of EACH scene provided by the user.
        Return a JSON object with a "scenes" list containing exactly one
        emotion analysis for every scene in the exact same order.

        Rules:
        - Return exactly one result for every scene.
        - Preserve the scene order.
        - Do not rewrite or modify the scene text.
        - Do not add events.
        - Analyze only the emotion expressed or implied.
        - Choose one dominant emotion per scene from:
          neutral, joy, sadness, anger, fear, surprise, disgust, tension.
        - Intensity must be between 0 and 1.
        - Choose an appropriate speaking pace from:
          very_slow, slow, normal, fast, very_fast.
        - Choose pause_after between 0 and 3 seconds.
    """

    human_prompt = """
        There are {scene_count} scenes in this batch.

        {scenes_block}
    """

    result = active_model.generate_structured(
        system_prompt=system_prompt,
        human_prompt=human_prompt,
        args={
            "scene_count": len(scenes),
            "scenes_block": "".join(scenes_text),
        },
        schema=EmotionBatchOutput,
    )

    emotions_data = result.model_dump().get("scenes", [])
    analyzed_scenes = []

    for index, scene in enumerate(scenes):
        emotion = (
            emotions_data[index]
            if index < len(emotions_data) and isinstance(emotions_data[index], dict)
            else {}
        )

        raw_emotion = str(emotion.get("emotion", "neutral")).lower()
        clean_emotion = raw_emotion if raw_emotion in VALID_EMOTIONS else "neutral"

        try:
            intensity = max(0.0, min(1.0, float(emotion.get("intensity", 0.5))))
        except (ValueError, TypeError):
            intensity = 0.5

        raw_pace = str(emotion.get("pace", "normal")).lower()
        clean_pace = raw_pace if raw_pace in VALID_PACES else "normal"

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

from typing import Optional

from config import lang_gemini_narrator_model
from lang_models import LangModel
from story_schemas import NarrationScript


def create_narration_script(
    story: str,
    model: Optional[LangModel] = None,
) -> dict:
    """Split a story chapter into ordered narration and dialogue scenes."""
    active_model = model or lang_gemini_narrator_model

    system_prompt = """
        You are a professional story narrator.

        Convert the provided story chapter into a narration script.

        Rules:
        - Preserve the original story events and order.
        - Do not add new characters, events, or dialogue.
        - Split narration and character dialogue into scenes.
        - Use NARRATOR as the speaker for narration.
        - Use the character's name as the speaker for dialogue.
        - Copy story narration and dialogue faithfully.
        - Do not paraphrase any sentence.
        - Do not add descriptions, imagery, emotions, or new details.
        - Every "text" value must come directly from the provided story chapter.
    """

    human_prompt = """
        Convert this story chapter into a narration script:

        {story}
    """

    result = active_model.generate_structured(
        system_prompt=system_prompt,
        human_prompt=human_prompt,
        args={"story": story},
        schema=NarrationScript,
    )

    narration_script = result.model_dump()

    if not narration_script.get("scenes"):
        raise ValueError("Narrator Agent returned no scenes.")

    return narration_script
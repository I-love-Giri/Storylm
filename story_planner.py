from typing import Optional

from config import lang_openrouter_model
from json_utils import extract_json
from lang_models import LangModel


def create_story_plan(
    story_idea: str,
    model: Optional[LangModel] = None,
) -> dict:
    """Create a structured 10-12 chapter story plan from a user prompt."""
    active_model = model or lang_openrouter_model

    system_prompt = """
        You are a professional story planner.

        Create a concise story plan suitable for a
        10-12 chapter story based on the given story idea.

        Return ONLY a valid JSON object.

        The JSON must contain these fields:
        - title
        - genre
        - setting
        - characters
        - conflict
        - beginning
        - middle
        - climax
        - ending

        The characters field must be an array of objects.

        Each character object must contain:
        - name
        - role
        - description

        Keep the plan focused and practical
        for a short story.

        Do not write the actual story.
        Do not use Markdown explanations.
    """

    human_prompt = "Story idea: {story_idea}"

    content = active_model.generate(
        system_prompt=system_prompt,
        human_prompt=human_prompt,
        args={"story_idea": story_idea},
    )

    data = extract_json(content)

    # Handle a single-element list containing a dictionary
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        data = data[0]

    if not isinstance(data, dict):
        raise ValueError("Expected story plan to be a JSON object.")

    data.setdefault("title", story_idea.title())
    data.setdefault("genre", "Horror")
    data.setdefault("setting", "Unknown setting")
    data.setdefault("conflict", "An unresolved mystery begins.")
    data.setdefault("beginning", "The story starts.")
    data.setdefault("middle", "The danger escalates.")
    data.setdefault("climax", "The final confrontation unfolds.")
    data.setdefault("ending", "The aftermath is revealed.")

    if (
        "characters" not in data
        or not isinstance(data["characters"], list)
        or not data["characters"]
    ):
        data["characters"] = [
            {
                "name": "Protagonist",
                "role": "Main Character",
                "description": "The lead investigator.",
            }
        ]

    return data


if __name__ == "__main__":
    story_idea = input("What kind of story do you want? ")
    result = create_story_plan(story_idea)
    print(result)

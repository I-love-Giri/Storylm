import json
from typing import Optional

from config import lang_openrouter_model
from lang_models import LangModel


def generate_story(
    story_plan: dict,
    characters: list,
    chapter: int,
    memory: Optional[list] = None,
    model: Optional[LangModel] = None,
) -> str:
    """Generate a story chapter using the plan, characters, and continuity memory."""
    active_model = model or lang_openrouter_model

    story_plan_json = json.dumps(story_plan, indent=2)
    characters_json = json.dumps(characters, indent=2)

    if memory is not None:
        memory_json = json.dumps(memory, indent=2)
        story_instruction = f"""
            This is Chapter {chapter}.

            Continue directly from the previous chapter.

            Use the current memory to maintain continuity.
            Develop the existing conflict.

            Do NOT restart the story.
            Do NOT repeat previous events.
            Do NOT resolve the overall story unless the story
            has naturally reached its final stage.

            End with a meaningful development or hook.
        """
    else:
        memory_json = "No previous story memory. This is the beginning of the story."
        story_instruction = """
            This is Chapter 1.

            Establish the setting, characters and main conflict.

            Do NOT resolve the main conflict.
            Do NOT end the overall story.

            End this chapter with a strong hook, discovery,
            danger, revelation, or unanswered question.
        """

    system_prompt = """
        You are a professional horror story writer.

        Write an immersive horror story.

        Rules:
        - Write between 500 and 700 words. Do not exceed 700 words.
        - Use the story plan as the original direction of the story.
        - Prioritize the current story memory when it conflicts with the original plan.
        - Keep character details consistent.
        - Use the current story memory to maintain continuity.
        - Do not restart the story when previous memory is provided.
        - Do not mention the story plan or memory.
        - Do not add explanations or notes after the story.
        - Use suspense, atmosphere and vivid descriptions.
    """

    human_prompt = """
        Here is the story plan:
        {story_plan_json}

        Here are the characters that must remain consistent:
        {characters_json}

        Here is the current story memory:
        {memory_json}

        {story_instruction}
    """

    story = active_model.generate(
        system_prompt=system_prompt,
        human_prompt=human_prompt,
        args={
            "story_plan_json": story_plan_json,
            "characters_json": characters_json,
            "memory_json": memory_json,
            "story_instruction": story_instruction,
        },
    )

    if not story or story.strip().lower().startswith("user safety"):
        raise ValueError("Story generation failed. Please try again.")

    return story


if __name__ == "__main__":
    from character_manager import get_characters
    from story_planner import create_story_plan

    story_idea = input("What kind of story do you want? ")
    story_plan = create_story_plan(story_idea)
    characters = get_characters(story_plan)
    story = generate_story(
        story_plan=story_plan,
        characters=characters,
        chapter=1,
        memory=None,
    )
    print(story)

import json
from typing import Optional

from config import lang_groq_model
from json_utils import extract_json
from lang_models import LangModel


def update_memory(
    story: str,
    characters: list,
    previous_memory: Optional[list] = None,
    model: Optional[LangModel] = None,
) -> list:
    """Update per-character continuity memory from the latest chapter."""
    active_model = model or lang_groq_model
    characters_json = json.dumps(characters, indent=2)

    if previous_memory is not None:
        previous_memory_json = json.dumps(previous_memory, indent=2)
    else:
        previous_memory_json = "No previous memory. This is the beginning of the story."

    system_prompt = """
        You are a story continuity manager.

        Analyze the provided story and update the character memory.

        For each character, maintain:
        - name
        - role
        - description
        - current_state (under 60 words)
        - important_events (keep up to 8 most relevant events)
        - relationships_changes (list of up to 7 relevant changes)

        Important rules:
        - Preserve name, role, and description exactly as they are.
        - Return a JSON object with a "characters" list containing
          one memory object for every original character.

        Expected structure:

        {
          "characters": [
            {
              "name": "...",
              "role": "...",
              "description": "...",
              "current_state": "...",
              "important_events": ["..."],
              "relationships_changes": ["..."]
            }
          ]
        }

        - Keep current_state under 60 words.
        - Do not use markdown explanations.
        - Return ONLY valid JSON.
    """

    human_prompt = """
        Here are the existing characters:

        {characters_json}

        Here is the previous story memory:

        {previous_memory_json}

        Here is the newly generated story:

        {story}

        Update the character memory based on what happened in the story.
    """

    try:
        memory_text = active_model.generate(
            system_prompt=system_prompt,
            human_prompt=human_prompt,
            args={
                "characters_json": characters_json,
                "previous_memory_json": previous_memory_json,
                "story": story,
            },
        )

        if not memory_text:
            raise ValueError("Model returned an empty response.")

        parsed_data = extract_json(memory_text)

        # Normalize response into a list
        memory_list = None

        if isinstance(parsed_data, list):
            memory_list = parsed_data
        elif isinstance(parsed_data, dict):
            for key in ("characters", "memory", "character_memory", "memories", "data"):
                if key in parsed_data and isinstance(parsed_data[key], list):
                    memory_list = parsed_data[key]
                    break

            if memory_list is None and "name" in parsed_data:
                memory_list = [parsed_data]

        if not memory_list:
            raise ValueError("Model did not return a valid list of character memories.")

        memory_by_name = {
            str(c.get("name", "")).strip().lower(): c
            for c in memory_list
            if isinstance(c, dict)
        }

        final_memory = []

        for orig in characters:
            orig_name = str(orig.get("name", "")).strip()
            matched = memory_by_name.get(orig_name.lower(), {})

            character_mem = {
                "name": orig_name,
                "role": orig.get("role", matched.get("role", "")),
                "description": orig.get("description", matched.get("description", "")),
                "current_state": matched.get(
                    "current_state", f"{orig_name} continues in the story."
                ),
                "important_events": matched.get("important_events", []),
                "relationships_changes": matched.get("relationships_changes", []),
            }

            if "voice_id" in orig:
                character_mem["voice_id"] = orig["voice_id"]

            final_memory.append(character_mem)

        return final_memory

    except Exception as error:
        print(f"Memory update failed: {error}")
        print("Preserving previous memory state.")
        return _build_fallback_memory(characters, previous_memory)


def _build_fallback_memory(characters: list, previous_memory: Optional[list]) -> list:
    """Safe fallback when memory cannot be updated by LLM."""
    if previous_memory and isinstance(previous_memory, list):
        return previous_memory

    fallback = []

    for c in characters:
        fallback.append(
            {
                "name": c.get("name", "Unknown"),
                "role": c.get("role", ""),
                "description": c.get("description", ""),
                "current_state": "Active in the story.",
                "important_events": [],
                "relationships_changes": [],
                **({"voice_id": c["voice_id"]} if "voice_id" in c else {}),
            }
        )

    return fallback

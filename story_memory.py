import json
import time
from openai import RateLimitError
from json_utils import extract_json


def update_memory(client, story, characters, previous_memory: list | None = None):
    characters_json = json.dumps(characters, indent=2)

    if previous_memory is not None:
        previous_memory_json = json.dumps(previous_memory, indent=2)
    else:
        previous_memory_json = "No previous memory. This is the beginning of the story."

    max_attempts = 3
    wait_times = [5, 15, 30]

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
        - Return a JSON object with a "characters" list containing one memory object for every original character:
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

    user_prompt = f"""
        Here are the existing characters:

        {characters_json}

        Here is the previous story memory:

        {previous_memory_json}

        Here is the newly generated story:

        {story}

        Update the character memory based on what happened in the story.
    """

    for attempt in range(1, max_attempts + 1):
        try:
            # First attempt with json_object format, fallback if unsupported
            create_kwargs = {
                "model": "openai/gpt-oss-20b",
                "max_tokens": 4000,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }

            try:
                response = client.chat.completions.create(
                    **create_kwargs,
                    response_format={"type": "json_object"},
                )
            except Exception:
                # Some endpoints/providers might reject response_format
                response = client.chat.completions.create(**create_kwargs)

            memory_text = response.choices[0].message.content

            if not memory_text:
                raise ValueError("Model returned an empty response.")

            parsed_data = extract_json(memory_text)

            # Normalize to a list of character memory objects
            memory_list = None
            if isinstance(parsed_data, list):
                memory_list = parsed_data
            elif isinstance(parsed_data, dict):
                for key in ("characters", "memory", "character_memory", "memories", "data"):
                    if key in parsed_data and isinstance(parsed_data[key], list):
                        memory_list = parsed_data[key]
                        break
                if memory_list is None:
                    # If dict contains a single character
                    if "name" in parsed_data:
                        memory_list = [parsed_data]

            if not memory_list:
                raise ValueError("Model did not return a valid list of character memories.")

            # Ensure all original characters exist and have required fields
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
                    "current_state": matched.get("current_state", f"{orig_name} continues in the story."),
                    "important_events": matched.get("important_events", []),
                    "relationships_changes": matched.get("relationships_changes", []),
                }

                if "voice_id" in orig:
                    character_mem["voice_id"] = orig["voice_id"]

                final_memory.append(character_mem)

            return final_memory

        except RateLimitError as error:
            error_text = str(error)
            if "free-models-per-day" in error_text:
                raise RuntimeError(
                    "free-model daily limit has been exhausted. "
                    "Wait for the daily reset or add credits to your account."
                ) from error

            if attempt < max_attempts:
                wait_seconds = wait_times[attempt - 1]
                print(f"Rate limited. Retrying memory update in {wait_seconds} seconds...")
                time.sleep(wait_seconds)
            else:
                print("Warning: Rate limit persisted. Preserving previous memory.")
                return _build_fallback_memory(characters, previous_memory)

        except Exception as error:
            if attempt < max_attempts:
                wait_seconds = wait_times[attempt - 1]
                print(f"Memory update notice ({error}). Retrying in {wait_seconds} seconds...")
                time.sleep(wait_seconds)
            else:
                print(f"Warning: Could not update memory after {max_attempts} attempts: {error}")
                print("Preserving previous memory state to allow story continuation.")
                return _build_fallback_memory(characters, previous_memory)


def _build_fallback_memory(characters, previous_memory):
    """Safe fallback when memory cannot be updated by LLM."""
    if previous_memory and isinstance(previous_memory, list):
        return previous_memory

    fallback = []
    for c in characters:
        fallback.append({
            "name": c.get("name", "Unknown"),
            "role": c.get("role", ""),
            "description": c.get("description", ""),
            "current_state": "Active in the story.",
            "important_events": [],
            "relationships_changes": [],
            **({"voice_id": c["voice_id"]} if "voice_id" in c else {}),
        })
    return fallback

from typing import Optional, TypedDict


class StoryState(TypedDict, total=False):
    # Entry / prompt
    story_idea: str

    # Story information
    story_plan: dict
    characters: list

    # Chapter information
    chapter: int
    story: str

    # Memory
    memory: Optional[list]
    memory_error: Optional[str]

    # Narration pipeline
    narration_script: Optional[dict]
    emotion_script: Optional[dict]
    voice_script: Optional[dict]

    # Audio
    voice_map: dict
    audio_path: Optional[str]
    audio_error: Optional[str]

    # Storage (stored as str so LangGraph checkpointers serialize cleanly)
    story_folder: str


State = StoryState

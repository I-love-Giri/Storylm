from typing import Any, Optional, TypedDict


class State(TypedDict, total=False):
    # Story information
    story_plan: dict
    characters: list

    # Chapter information
    chapter: int
    story: str

    # Memory
    memory: Optional[list]

    # Narration pipeline
    narration_script: Any
    emotion_script: Any
    voice_script: Any

    # Audio
    voice_map: dict
    audio_path: Any

    # Storage
    story_folder: Any

    # Error tracking
    audio_error: Optional[str]

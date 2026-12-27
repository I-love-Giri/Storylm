from pathlib import Path

from character_manager import get_characters
from emotion_analyzer import analyze_emotions
from graph.state import StoryState
from narrator_agent import create_narration_script
from story_generator import generate_story
from story_memory import update_memory
from story_planner import create_story_plan
from story_storage import (
    create_story_folder,
    save_chapter,
    save_chapter_audio,
    save_characters,
    save_memory,
    save_narration_script,
    save_story_setup,
)
from tts_engine import assign_character_voices, generate_audio
from voice_director import direct_voices


def plan_story_node(state: StoryState) -> dict:
    """Create the initial story plan, character list, and storage folder."""
    story_idea = state["story_idea"]
    story_plan = create_story_plan(story_idea)
    characters = get_characters(story_plan)

    story_name = story_plan.get("title", story_idea)
    story_folder = create_story_folder(story_name)
    save_story_setup(story_folder, story_plan, characters)

    return {
        "story_plan": story_plan,
        "characters": characters,
        "story_folder": str(story_folder),
        "memory": None,
        "chapter": 1,
    }


def assign_voices_node(state: StoryState) -> dict:
    """Assign and persist consistent TTS voices for every character."""
    characters = [dict(c) for c in state["characters"]]
    voice_map = assign_character_voices(characters)
    save_characters(state["story_folder"], characters)

    return {
        "characters": characters,
        "voice_map": voice_map,
    }


def generate_chapter_node(state: StoryState) -> dict:
    """Generate the next story chapter and immediately persist it to disk."""
    chapter = state.get("chapter", 1)
    story = generate_story(
        story_plan=state["story_plan"],
        characters=state["characters"],
        chapter=chapter,
        memory=state.get("memory"),
    )
    save_chapter(state["story_folder"], chapter, story)

    return {
        "chapter": chapter,
        "story": story,
        "memory_error": None,
        "audio_error": None,
        "narration_script": None,
        "emotion_script": None,
        "voice_script": None,
        "audio_path": None,
    }


def update_memory_node(state: StoryState) -> dict:
    """Update and persist character continuity memory without halting on failure."""
    try:
        updated_memory = update_memory(
            story=state["story"],
            characters=state["characters"],
            previous_memory=state.get("memory"),
        )
        save_memory(state["story_folder"], updated_memory)
        return {"memory": updated_memory, "memory_error": None}
    except Exception as error:
        print(f"[ERROR] update_memory failed: {error}", flush=True)
        return {"memory_error": str(error)}


def create_narration_node(state: StoryState) -> dict:
    """Convert the generated chapter into a structured narration script."""
    try:
        narration_script = create_narration_script(state["story"])
        save_narration_script(
            state["story_folder"],
            state["chapter"],
            narration_script,
        )
        return {"narration_script": narration_script, "audio_error": None}
    except Exception as error:
        print(f"[ERROR] create_narration failed: {error}", flush=True)
        return {"audio_error": f"create_narration: {error}"}


def analyze_emotions_node(state: StoryState) -> dict:
    """Analyze per-scene emotion, intensity, pace, and post-scene pauses."""
    try:
        emotion_script = analyze_emotions(state["narration_script"])
        return {"emotion_script": emotion_script, "audio_error": None}
    except Exception as error:
        print(f"[ERROR] analyze_emotions failed: {error}", flush=True)
        return {"audio_error": f"analyze_emotions: {error}"}


def direct_voices_node(state: StoryState) -> dict:
    """Translate emotional annotations into TTS voice direction parameters."""
    try:
        voice_script = direct_voices(state["emotion_script"])
        return {"voice_script": voice_script, "audio_error": None}
    except Exception as error:
        print(f"[ERROR] direct_voices failed: {error}", flush=True)
        return {"audio_error": f"direct_voices: {error}"}


def synthesize_audio_node(state: StoryState) -> dict:
    """Synthesize and export the chapter WAV audio file."""
    try:
        audio_path = Path(state["story_folder"]) / f"chapter_{state['chapter']}_audio.wav"
        generate_audio(
            state["voice_script"],
            audio_path,
            state.get("voice_map"),
        )
        save_chapter_audio(state["story_folder"], state["chapter"], audio_path)
        return {"audio_path": str(audio_path), "audio_error": None}
    except Exception as error:
        print(f"[ERROR] synthesize_audio failed: {error}", flush=True)
        return {"audio_error": f"synthesize_audio: {error}"}


def advance_chapter_node(state: StoryState) -> dict:
    """Increment the chapter counter after completing a chapter pass."""
    return {"chapter": state.get("chapter", 1) + 1}

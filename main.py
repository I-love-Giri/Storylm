import uuid

from graph import create_story_app
from story_storage import list_saved_stories, load_story_state


def get_story_idea():
    return input("What kind of story do you want? ")


def get_story_mode():
    print("\n1. Start a new story")
    print("2. Continue a saved story")

    while True:
        choice = input("Enter your choice (1 or 2):")
        if choice in ["1", "2"]:
            return choice
        print("Please enter 1 or 2.")


def print_node_update(node_name: str, update: dict) -> None:
    """Display user-facing progress for each completed LangGraph node."""
    if not isinstance(update, dict):
        return

    if node_name == "assign_voices":
        voice_map = update.get("voice_map", {})
        print("\n--- Character Voice Assignments ---")
        for character_name, voice_id in voice_map.items():
            print(f"{character_name}: {voice_id}")

    elif node_name == "generate_chapter":
        chapter = update.get("chapter")
        story = update.get("story", "")
        print(f"\n--- CHAPTER {chapter} ---\n")
        print(story)

    elif node_name == "update_memory":
        if update.get("memory_error"):
            print(
                f"\nWarning: Memory update had an issue ({update['memory_error']}), "
                "continuing story pipeline."
            )
        else:
            print("\n--- UPDATED MEMORY ---\n")
            print(update.get("memory"))

    elif node_name == "create_narration":
        if update.get("audio_error"):
            print(f"\nAudio/Narration generation encountered an issue: {update['audio_error']}")
        else:
            print("\nNarration script saved.")

    elif node_name in ("analyze_emotions", "synthesize_audio"):
        if update.get("audio_error"):
            print(f"\nAudio/Narration generation encountered an issue: {update['audio_error']}")

    elif node_name == "direct_voices":
        if update.get("audio_error"):
            print(f"\nAudio/Narration generation encountered an issue: {update['audio_error']}")
        else:
            print("\n--- Voice Directions ---")
            print(update.get("voice_script"))


if __name__ == "__main__":
    mode = get_story_mode()
    app = create_story_app(use_checkpointer=True)
    config = {"configurable": {"thread_id": f"story-{uuid.uuid4().hex[:8]}"}}

    if mode == "1":
        story_idea = get_story_idea()
        graph_input = {"story_idea": story_idea}
    else:
        saved_stories = list_saved_stories()

        if not saved_stories:
            print("\nNo saved stories found.")
            raise SystemExit

        print("\nSaved stories:")

        for index, folder in enumerate(saved_stories, start=1):
            print(f"{index}. {folder.name}")

        while True:
            choice = input("\nChoose a story number: ")

            if choice.isdigit():
                selected_index = int(choice) - 1

                if 0 <= selected_index < len(saved_stories):
                    story_folder = saved_stories[selected_index]
                    break

            print("Please enter a valid story number.")

        story_plan, characters, memory, chapter = load_story_state(story_folder)

        print(f"\nContinuing: {story_folder.name}")
        print(f"Starting from Chapter {chapter}")

        graph_input = {
            "story_plan": story_plan,
            "characters": characters,
            "memory": memory,
            "chapter": chapter,
            "story_folder": str(story_folder),
        }

    while True:
        for event in app.stream(graph_input, config=config, stream_mode="updates"):
            for node_name, update in event.items():
                print_node_update(node_name, update)

        choice = input("\nGenerate another chapter? (y/n): ")

        if choice.lower() != "y":
            break

        snapshot = app.get_state(config)
        next_chapter = snapshot.values.get("chapter", 1)
        graph_input = {"chapter": next_chapter}

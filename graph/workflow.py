from typing import Any, Callable, Mapping, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from graph.nodes import (
    advance_chapter_node,
    analyze_emotions_node,
    assign_voices_node,
    create_narration_node,
    direct_voices_node,
    generate_chapter_node,
    plan_story_node,
    synthesize_audio_node,
    update_memory_node,
)
from graph.state import StoryState


def route_entry(state: StoryState) -> str:
    """Route new stories through planning/voice setup and saved stories straight to generation."""
    if not state.get("story_plan"):
        return "plan_story"
    if not state.get("voice_map"):
        return "assign_voices"
    return "generate_chapter"


def _route_audio_stage(next_node: str) -> Callable[[StoryState], str]:
    def router(state: StoryState) -> str:
        if state.get("audio_error"):
            return "advance_chapter"
        return next_node

    return router


def build_story_graph(
    checkpointer: Optional[Any] = None,
    node_overrides: Optional[Mapping[str, Callable[[StoryState], dict]]] = None,
):
    """Build and compile the LangGraph story generation and audio pipeline."""
    nodes = {
        "plan_story": plan_story_node,
        "assign_voices": assign_voices_node,
        "generate_chapter": generate_chapter_node,
        "update_memory": update_memory_node,
        "create_narration": create_narration_node,
        "analyze_emotions": analyze_emotions_node,
        "direct_voices": direct_voices_node,
        "synthesize_audio": synthesize_audio_node,
        "advance_chapter": advance_chapter_node,
    }
    if node_overrides:
        nodes.update(node_overrides)

    builder = StateGraph(StoryState)

    for name, fn in nodes.items():
        builder.add_node(name, fn)

    builder.add_conditional_edges(
        START,
        route_entry,
        {
            "plan_story": "plan_story",
            "assign_voices": "assign_voices",
            "generate_chapter": "generate_chapter",
        },
    )
    builder.add_edge("plan_story", "assign_voices")
    builder.add_edge("assign_voices", "generate_chapter")
    builder.add_edge("generate_chapter", "update_memory")
    builder.add_edge("update_memory", "create_narration")

    builder.add_conditional_edges(
        "create_narration",
        _route_audio_stage("analyze_emotions"),
        {
            "analyze_emotions": "analyze_emotions",
            "advance_chapter": "advance_chapter",
        },
    )
    builder.add_conditional_edges(
        "analyze_emotions",
        _route_audio_stage("direct_voices"),
        {
            "direct_voices": "direct_voices",
            "advance_chapter": "advance_chapter",
        },
    )
    builder.add_conditional_edges(
        "direct_voices",
        _route_audio_stage("synthesize_audio"),
        {
            "synthesize_audio": "synthesize_audio",
            "advance_chapter": "advance_chapter",
        },
    )
    builder.add_edge("synthesize_audio", "advance_chapter")
    builder.add_edge("advance_chapter", END)

    return builder.compile(checkpointer=checkpointer)


def create_story_app(use_checkpointer: bool = True):
    """Convenience factory returning a compiled LangGraph app with optional MemorySaver."""
    checkpointer = MemorySaver() if use_checkpointer else None
    return build_story_graph(checkpointer=checkpointer)

import os
import threading
import uuid
from pathlib import Path
from typing import Any, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

import story_storage
import supabase_store
from graph import create_story_app

app = FastAPI(
    title="StoryLM API",
    description="LangGraph + LangChain story generation and audio narration API.",
    version="1.1.0",
)

_raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
_allowed_origins = (
    ["*"]
    if _raw_origins == "*"
    else [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=_allowed_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_JOBS_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}

NODE_LABELS = {
    "plan_story": "Planning story & characters",
    "assign_voices": "Assigning character voices",
    "generate_chapter": "Writing chapter",
    "update_memory": "Updating character memory",
    "create_narration": "Creating narration script",
    "analyze_emotions": "Analyzing scene emotions",
    "direct_voices": "Directing TTS voices",
    "synthesize_audio": "Synthesizing chapter audio",
    "advance_chapter": "Finalizing chapter",
}


class CreateStoryRequest(BaseModel):
    story_idea: str = Field(..., min_length=1, description="Prompt or idea for the new story.")


class StorySummary(BaseModel):
    story_id: str
    title: str
    genre: str
    chapter_count: int
    audio_count: int
    has_memory: bool


class ChapterInfo(BaseModel):
    chapter: int
    text: str
    has_audio: bool
    audio_url: Optional[str] = None


class StoryDetailResponse(BaseModel):
    story_id: str
    story_plan: dict
    characters: list
    memory: Optional[list] = None
    next_chapter: int
    chapters: List[ChapterInfo]


class ChapterRunResponse(BaseModel):
    story_id: str
    story_plan: dict
    characters: list
    voice_map: dict
    chapter: int
    next_chapter: int
    story: str
    memory: Optional[list] = None
    memory_error: Optional[str] = None
    audio_url: Optional[str] = None
    audio_error: Optional[str] = None


class JobStartResponse(BaseModel):
    job_id: str
    status: str
    story_id: Optional[str] = None


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    current_step: Optional[str] = None
    completed_steps: List[str] = Field(default_factory=list)
    story_id: Optional[str] = None
    result: Optional[ChapterRunResponse] = None
    error: Optional[str] = None


def _validate_story_id(story_id: str) -> None:
    if not story_id or "/" in story_id or "\\" in story_id or ".." in story_id:
        raise HTTPException(status_code=400, detail="Invalid story_id.")


def _resolve_story_folder(story_id: str) -> Path:
    """Safely resolve a story folder inside STORIES_FOLDER."""
    _validate_story_id(story_id)

    base = story_storage.STORIES_FOLDER.resolve()
    folder = (base / story_id).resolve()

    if folder.parent != base or not folder.is_dir():
        raise HTTPException(status_code=404, detail=f"Story '{story_id}' not found.")

    return folder


def _build_audio_url(story_id: str, chapter: int, audio_path: Optional[str]) -> Optional[str]:
    if audio_path and Path(audio_path).is_file():
        return f"/stories/{story_id}/chapters/{chapter}/audio"
    return None


def _execute_story_job(job_id: str, graph_input: dict[str, Any], story_id: Optional[str] = None) -> None:
    """Run the LangGraph pipeline in a background thread and track node progress."""
    try:
        story_app = create_story_app(use_checkpointer=False)
        merged_state: dict[str, Any] = dict(graph_input)

        for event in story_app.stream(graph_input, stream_mode="updates"):
            for node_name, update in event.items():
                if isinstance(update, dict):
                    merged_state.update(update)

                resolved_story_id = story_id
                if not resolved_story_id and merged_state.get("story_folder"):
                    resolved_story_id = Path(merged_state["story_folder"]).name

                with _JOBS_LOCK:
                    job = _JOBS[job_id]
                    job["current_step"] = NODE_LABELS.get(node_name, node_name)
                    job["completed_steps"].append(node_name)
                    if resolved_story_id:
                        job["story_id"] = resolved_story_id

        story_folder = Path(merged_state["story_folder"])
        final_story_id = story_folder.name
        generated_chapter = merged_state.get("chapter", 2) - 1

        response = ChapterRunResponse(
            story_id=final_story_id,
            story_plan=merged_state["story_plan"],
            characters=merged_state["characters"],
            voice_map=merged_state.get("voice_map", {}),
            chapter=generated_chapter,
            next_chapter=merged_state.get("chapter", generated_chapter + 1),
            story=merged_state["story"],
            memory=merged_state.get("memory"),
            memory_error=merged_state.get("memory_error"),
            audio_url=_build_audio_url(
                final_story_id, generated_chapter, merged_state.get("audio_path")
            ),
            audio_error=merged_state.get("audio_error"),
        )

        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["status"] = "completed"
            job["story_id"] = final_story_id
            job["result"] = response
    except Exception as error:
        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["status"] = "failed"
            job["error"] = str(error)


def _start_job(graph_input: dict[str, Any], story_id: Optional[str] = None) -> JobStartResponse:
    job_id = uuid.uuid4().hex[:12]
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "current_step": "Starting pipeline",
            "completed_steps": [],
            "story_id": story_id,
            "result": None,
            "error": None,
        }

    worker = threading.Thread(
        target=_execute_story_job,
        args=(job_id, graph_input, story_id),
        daemon=True,
    )
    worker.start()

    return JobStartResponse(job_id=job_id, status="running", story_id=story_id)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str) -> JobStatusResponse:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        return JobStatusResponse(**job)


@app.get("/stories", response_model=List[StorySummary])
def list_stories() -> List[StorySummary]:
    if supabase_store.is_enabled():
        return [StorySummary(**item) for item in supabase_store.list_stories()]

    folders = sorted(
        story_storage.list_saved_stories(),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    summaries: List[StorySummary] = []

    for folder in folders:
        plan_file = folder / "story_plan.json"
        if not plan_file.is_file():
            continue

        try:
            plan = story_storage.load_json(plan_file)
        except Exception:
            plan = {}

        chapter_count = len(list(folder.glob("chapter_*.txt")))
        audio_count = len(list(folder.glob("chapter_*_audio.wav")))
        summaries.append(
            StorySummary(
                story_id=folder.name,
                title=plan.get("title", folder.name),
                genre=plan.get("genre", "Unknown"),
                chapter_count=chapter_count,
                audio_count=audio_count,
                has_memory=(folder / "memory.json").is_file(),
            )
        )

    return summaries


@app.get("/stories/{story_id}", response_model=StoryDetailResponse)
def get_story(story_id: str) -> StoryDetailResponse:
    _validate_story_id(story_id)
    if supabase_store.is_enabled():
        data = supabase_store.get_story(story_id)
        if not data:
            raise HTTPException(status_code=404, detail=f"Story '{story_id}' not found.")
        return StoryDetailResponse(**data)

    folder = _resolve_story_folder(story_id)

    try:
        story_plan, characters, memory, next_chapter = story_storage.load_story_state(folder)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="Story metadata files are missing.") from error

    chapters: List[ChapterInfo] = []
    chapter_files = sorted(
        folder.glob("chapter_*.txt"),
        key=lambda p: int(p.stem.split("_")[1]) if p.stem.split("_")[1].isdigit() else 0,
    )

    for chapter_file in chapter_files:
        suffix = chapter_file.stem.split("_")[1]
        if not suffix.isdigit():
            continue
        chapter_num = int(suffix)
        audio_file = folder / f"chapter_{chapter_num}_audio.wav"
        has_audio = audio_file.is_file()
        chapters.append(
            ChapterInfo(
                chapter=chapter_num,
                text=chapter_file.read_text(encoding="utf-8"),
                has_audio=has_audio,
                audio_url=f"/stories/{story_id}/chapters/{chapter_num}/audio" if has_audio else None,
            )
        )

    return StoryDetailResponse(
        story_id=story_id,
        story_plan=story_plan,
        characters=characters,
        memory=memory,
        next_chapter=next_chapter,
        chapters=chapters,
    )


@app.post("/stories", response_model=JobStartResponse, status_code=202)
def create_story(request: CreateStoryRequest) -> JobStartResponse:
    story_idea = request.story_idea.strip()
    if not story_idea:
        raise HTTPException(status_code=400, detail="story_idea cannot be empty.")

    return _start_job({"story_idea": story_idea})


@app.post("/stories/{story_id}/chapters", response_model=JobStartResponse, status_code=202)
def generate_next_chapter(story_id: str) -> JobStartResponse:
    _validate_story_id(story_id)
    if supabase_store.is_enabled():
        data = supabase_store.get_story(story_id)
        if not data:
            raise HTTPException(status_code=404, detail=f"Story '{story_id}' not found.")
        story_plan = data["story_plan"]
        characters = data["characters"]
        memory = data["memory"]
        next_chapter = data["next_chapter"]
        folder = story_storage.STORIES_FOLDER / story_id
        folder.mkdir(parents=True, exist_ok=True)
    else:
        folder = _resolve_story_folder(story_id)
        try:
            story_plan, characters, memory, next_chapter = story_storage.load_story_state(folder)
        except FileNotFoundError as error:
            raise HTTPException(status_code=404, detail="Story metadata files are missing.") from error

    return _start_job(
        {
            "story_plan": story_plan,
            "characters": characters,
            "memory": memory,
            "chapter": next_chapter,
            "story_folder": str(folder),
        },
        story_id=story_id,
    )


@app.get("/stories/{story_id}/chapters/{chapter}/audio")
def get_chapter_audio(story_id: str, chapter: int):
    _validate_story_id(story_id)
    if supabase_store.is_enabled():
        audio_bytes = supabase_store.download_audio(story_id, chapter)
        if audio_bytes is not None:
            return Response(
                content=audio_bytes,
                media_type="audio/wav",
                headers={"Content-Disposition": f'inline; filename="chapter_{chapter}_audio.wav"'},
            )
        raise HTTPException(
            status_code=404,
            detail=f"Audio for chapter {chapter} of '{story_id}' not found.",
        )

    folder = _resolve_story_folder(story_id)
    audio_file = folder / f"chapter_{chapter}_audio.wav"

    if not audio_file.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Audio for chapter {chapter} of '{story_id}' not found.",
        )

    return FileResponse(
        path=audio_file,
        media_type="audio/wav",
        filename=audio_file.name,
    )

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

_CLIENT = None
_AUDIO_BUCKET = os.getenv("SUPABASE_AUDIO_BUCKET", "story-audio")


def is_enabled() -> bool:
    """Return True when Supabase credentials are configured in the environment."""
    return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


def _normalize_supabase_url(raw_url: str) -> str:
    url = raw_url.strip().rstrip("/")
    for suffix in ("/rest/v1", "/auth/v1", "/storage/v1"):
        if url.endswith(suffix):
            url = url[: -len(suffix)].rstrip("/")
    return url


def _get_client():
    global _CLIENT
    if _CLIENT is None:
        from supabase import create_client

        url = _normalize_supabase_url(os.environ["SUPABASE_URL"])
        key = os.environ["SUPABASE_SERVICE_ROLE_KEY"].strip()
        _CLIENT = create_client(url, key)
    return _CLIENT


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_story_setup(story_id: str, story_plan: dict, characters: list) -> None:
    if not is_enabled():
        return
    client = _get_client()
    client.table("stories").upsert(
        {
            "id": story_id,
            "title": story_plan.get("title", story_id),
            "genre": story_plan.get("genre", "Unknown"),
            "story_plan": story_plan,
            "characters": characters,
            "updated_at": _now_iso(),
        }
    ).execute()


def save_characters(story_id: str, characters: list) -> None:
    if not is_enabled():
        return
    client = _get_client()
    client.table("stories").update(
        {"characters": characters, "updated_at": _now_iso()}
    ).eq("id", story_id).execute()


def save_memory(story_id: str, memory: Any) -> None:
    if not is_enabled():
        return
    client = _get_client()
    client.table("stories").update(
        {"memory": memory, "updated_at": _now_iso()}
    ).eq("id", story_id).execute()


def save_chapter(story_id: str, chapter_number: int, text: str) -> None:
    if not is_enabled():
        return
    client = _get_client()
    client.table("chapters").upsert(
        {
            "story_id": story_id,
            "chapter_number": chapter_number,
            "text": text,
        }
    ).execute()
    client.table("stories").update({"updated_at": _now_iso()}).eq("id", story_id).execute()


def save_narration_script(story_id: str, chapter_number: int, narration_script: dict) -> None:
    if not is_enabled():
        return
    client = _get_client()
    client.table("chapters").update(
        {"narration_script": narration_script}
    ).eq("story_id", story_id).eq("chapter_number", chapter_number).execute()


def upload_audio(story_id: str, chapter_number: int, local_audio_path: Path | str) -> Optional[str]:
    if not is_enabled():
        return None
    audio_file = Path(local_audio_path)
    if not audio_file.is_file():
        return None

    storage_path = f"{story_id}/chapter_{chapter_number}_audio.wav"
    client = _get_client()
    data = audio_file.read_bytes()

    client.storage.from_(_AUDIO_BUCKET).upload(
        path=storage_path,
        file=data,
        file_options={"content-type": "audio/wav", "upsert": "true"},
    )
    client.table("chapters").update(
        {"audio_storage_path": storage_path}
    ).eq("story_id", story_id).eq("chapter_number", chapter_number).execute()
    client.table("stories").update({"updated_at": _now_iso()}).eq("id", story_id).execute()
    return storage_path


def download_audio(story_id: str, chapter_number: int) -> Optional[bytes]:
    if not is_enabled():
        return None
    client = _get_client()
    resp = (
        client.table("chapters")
        .select("audio_storage_path")
        .eq("story_id", story_id)
        .eq("chapter_number", chapter_number)
        .limit(1)
        .execute()
    )
    rows = resp.data or []
    if not rows or not rows[0].get("audio_storage_path"):
        return None

    storage_path = rows[0]["audio_storage_path"]
    return client.storage.from_(_AUDIO_BUCKET).download(storage_path)


def list_stories() -> list[dict]:
    client = _get_client()
    stories_resp = (
        client.table("stories")
        .select("id, title, genre, memory, updated_at")
        .order("updated_at", desc=True)
        .execute()
    )
    chapters_resp = (
        client.table("chapters")
        .select("story_id, audio_storage_path")
        .execute()
    )

    counts: dict[str, dict[str, int]] = {}
    for row in chapters_resp.data or []:
        sid = row["story_id"]
        entry = counts.setdefault(sid, {"chapter_count": 0, "audio_count": 0})
        entry["chapter_count"] += 1
        if row.get("audio_storage_path"):
            entry["audio_count"] += 1

    summaries = []
    for s in stories_resp.data or []:
        sid = s["id"]
        c = counts.get(sid, {"chapter_count": 0, "audio_count": 0})
        summaries.append(
            {
                "story_id": sid,
                "title": s.get("title") or sid,
                "genre": s.get("genre") or "Unknown",
                "chapter_count": c["chapter_count"],
                "audio_count": c["audio_count"],
                "has_memory": s.get("memory") is not None,
            }
        )
    return summaries


def get_story(story_id: str) -> Optional[dict]:
    client = _get_client()
    story_resp = (
        client.table("stories")
        .select("id, title, genre, story_plan, characters, memory")
        .eq("id", story_id)
        .limit(1)
        .execute()
    )
    rows = story_resp.data or []
    if not rows:
        return None

    story = rows[0]
    chapters_resp = (
        client.table("chapters")
        .select("chapter_number, text, audio_storage_path")
        .eq("story_id", story_id)
        .order("chapter_number")
        .execute()
    )
    chapters = chapters_resp.data or []
    next_chapter = (max((c["chapter_number"] for c in chapters), default=0)) + 1

    return {
        "story_id": story_id,
        "story_plan": story.get("story_plan") or {},
        "characters": story.get("characters") or [],
        "memory": story.get("memory"),
        "next_chapter": next_chapter,
        "chapters": [
            {
                "chapter": c["chapter_number"],
                "text": c["text"],
                "has_audio": bool(c.get("audio_storage_path")),
                "audio_url": (
                    f"/stories/{story_id}/chapters/{c['chapter_number']}/audio"
                    if c.get("audio_storage_path")
                    else None
                ),
            }
            for c in chapters
        ],
    }

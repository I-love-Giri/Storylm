import os
import time
import requests
import streamlit as st

def _get_default_api_url() -> str:
    env_url = os.getenv("STORYLM_API_URL")
    if env_url:
        return env_url
    try:
        return st.secrets["STORYLM_API_URL"]
    except Exception:
        return "http://127.0.0.1:8000"


DEFAULT_API_URL = _get_default_api_url()
POLL_INTERVAL_SECONDS = 2.0

st.set_page_config(page_title="StoryLM", page_icon="📖", layout="wide")


def api_get(base_url: str, path: str, timeout: int = 15):
    resp = requests.get(f"{base_url.rstrip('/')}{path}", timeout=timeout)
    resp.raise_for_status()
    return resp


def api_post(base_url: str, path: str, json_body: dict | None = None, timeout: int = 30):
    resp = requests.post(f"{base_url.rstrip('/')}{path}", json=json_body, timeout=timeout)
    resp.raise_for_status()
    return resp


def poll_job_until_done(base_url: str, job_id: str) -> dict | None:
    """Poll GET /jobs/{job_id} with live LangGraph step progress until finished."""
    with st.status("Running StoryLM pipeline...", expanded=True) as status_box:
        log_placeholder = st.empty()
        last_steps: list[str] = []

        while True:
            job = api_get(base_url, f"/jobs/{job_id}", timeout=15).json()
            current_step = job.get("current_step") or "Working..."
            completed_steps = job.get("completed_steps", [])

            if completed_steps != last_steps:
                last_steps = list(completed_steps)
                if last_steps:
                    log_placeholder.markdown(
                        "\n".join(f"- ✅ `{step}`" for step in last_steps)
                    )

            status_box.update(label=f"Pipeline running: {current_step}", state="running")

            if job["status"] == "completed":
                status_box.update(label="Chapter generated!", state="complete", expanded=False)
                return job

            if job["status"] == "failed":
                status_box.update(label="Generation failed", state="error", expanded=True)
                st.error(job.get("error") or "Unknown pipeline error")
                return None

            time.sleep(POLL_INTERVAL_SECONDS)


def render_story_view(base_url: str, story_detail: dict) -> None:
    """Render story metadata, chapters, audio players, and next-chapter button."""
    story_id = story_detail["story_id"]
    plan = story_detail.get("story_plan", {})
    characters = story_detail.get("characters", [])
    memory = story_detail.get("memory")
    chapters = story_detail.get("chapters", [])
    next_chapter = story_detail.get("next_chapter", len(chapters) + 1)

    st.subheader(plan.get("title", story_id))
    st.caption(f"Genre: {plan.get('genre', 'Unknown')} | Setting: {plan.get('setting', 'Unknown')}")

    col1, col2 = st.columns([2, 1])

    with col1:
        chapter_errors = st.session_state.get("chapter_audio_errors", {})
        for ch in chapters:
            ch_num = ch["chapter"]
            has_audio = bool(ch.get("has_audio") and ch.get("audio_url"))
            is_latest = ch_num == len(chapters)
            label = f"Chapter {ch_num} {'🔊' if has_audio else ''}"

            with st.expander(label, expanded=is_latest or has_audio):
                st.write(ch["text"])
                if has_audio:
                    try:
                        audio_resp = api_get(base_url, ch["audio_url"], timeout=60)
                        st.audio(audio_resp.content, format="audio/wav")
                    except Exception as err:
                        st.warning(f"Could not load audio: {err}")
                else:
                    err_detail = chapter_errors.get(f"{story_id}:{ch_num}")
                    if err_detail:
                        st.warning(f"Audio generation failed: `{err_detail}`")
                    else:
                        st.caption("No audio file was generated for this chapter.")

        if st.button(
            f"Generate Chapter {next_chapter}",
            type="primary",
            key=f"gen_{story_id}_{next_chapter}",
        ):
            try:
                job_info = api_post(base_url, f"/stories/{story_id}/chapters").json()
                finished = poll_job_until_done(base_url, job_info["job_id"])
                if finished:
                    result = finished.get("result") or {}
                    if result.get("memory_error"):
                        st.session_state["last_memory_error"] = result["memory_error"]
                    if result.get("audio_error"):
                        st.session_state.setdefault("chapter_audio_errors", {})[
                            f"{story_id}:{next_chapter}"
                        ] = result["audio_error"]
                    st.rerun()
            except requests.HTTPError as err:
                st.error(f"API error: {err.response.text if err.response else err}")
            except Exception as err:
                st.error(f"Failed to generate chapter: {err}")

    with col2:
        with st.expander("Story Plan", expanded=False):
            st.json(plan)

        with st.expander("Characters & Voices", expanded=True):
            for char in characters:
                voice = char.get("voice_id", "Unassigned")
                st.markdown(f"**{char.get('name', 'Unknown')}** ({char.get('role', '')}) — `{voice}`")
                if char.get("description"):
                    st.caption(char["description"])

        with st.expander("Character Memory", expanded=False):
            if memory:
                st.json(memory)
            else:
                st.info("No memory recorded yet.")


# --- Sidebar ---
with st.sidebar:
    st.title("📖 StoryLM")
    api_url = st.text_input("FastAPI Backend URL", value=DEFAULT_API_URL).strip()

    backend_ok = False
    health_error = None
    is_local = api_url.startswith("http://127.0.0.1") or api_url.startswith("http://localhost")
    try:
        health = api_get(api_url, "/health", timeout=15).json()
        backend_ok = health.get("status") == "ok"
    except requests.Timeout:
        health_error = "timeout"
    except Exception as err:
        health_error = str(err)

    if backend_ok:
        st.success("Backend connected")
    elif health_error == "timeout" and not is_local:
        st.warning("Backend is waking up (Render free tier can take 30–60s).")
        if st.button("Retry connection"):
            st.rerun()
    else:
        if is_local:
            st.error("Backend unreachable. Start it with: `uvicorn api:app --reload`")
        else:
            st.error("Backend unreachable (it may be waking up or redeploying).")
            if st.button("Wake up / Retry"):
                with st.spinner("Waking up Render backend (up to 60s)..."):
                    try:
                        api_get(api_url, "/health", timeout=60)
                    except Exception:
                        pass
                st.rerun()

    mode = st.radio("Mode", ["Start New Story", "Continue Saved Story"])

    if mode == "Continue Saved Story" and backend_ok:
        if st.button("Refresh Saved Stories"):
            st.rerun()

        try:
            stories = api_get(api_url, "/stories").json()
        except Exception as err:
            st.error(f"Could not fetch stories: {err}")
            stories = []

        if stories:
            options = {}
            for s in stories:
                audio_badge = f" | 🔊 {s['audio_count']}" if s.get("audio_count", 0) > 0 else ""
                label = f"{s['title']} ({s['chapter_count']} ch{audio_badge}) — {s['story_id']}"
                options[label] = s["story_id"]

            selected_label = st.selectbox("Saved Stories", list(options.keys()))
            st.session_state["selected_story_id"] = options[selected_label]
        else:
            st.info("No saved stories found yet.")
            st.session_state.pop("selected_story_id", None)


# --- Main Content ---
st.header("StoryLM — AI Story & Audio Studio")

if not backend_ok:
    if is_local:
        st.info("Start the FastAPI server first:\n```bash\n.venv/bin/uvicorn api:app --reload\n```")
    else:
        st.info(
            "Your Render backend is waking up or temporarily unreachable. "
            "Wait a few seconds and click **Retry connection** / **Wake up / Retry** in the sidebar.\n\n"
            f"Current API URL: `{api_url}`"
        )
    st.stop()

if mode == "Start New Story":
    with st.form("new_story_form"):
        story_idea = st.text_input(
            "What kind of story do you want?",
            placeholder="e.g., A lonely lighthouse keeper hears Morse code from beneath the sea...",
        )
        submitted = st.form_submit_button("Create Story & Generate Chapter 1", type="primary")

    if submitted:
        if not story_idea.strip():
            st.warning("Please enter a story idea.")
        else:
            try:
                job_info = api_post(
                    api_url, "/stories", json_body={"story_idea": story_idea}
                ).json()
                finished = poll_job_until_done(base_url=api_url, job_id=job_info["job_id"])
                if finished:
                    result = finished.get("result") or {}
                    st.session_state["active_new_story_id"] = finished["story_id"]
                    if result.get("memory_error"):
                        st.warning(f"Memory update issue: {result['memory_error']}")
                    if result.get("audio_error"):
                        st.session_state.setdefault("chapter_audio_errors", {})[
                            f"{finished['story_id']}:1"
                        ] = result["audio_error"]
                        st.warning(f"Audio generation issue: {result['audio_error']}")
            except requests.HTTPError as err:
                st.error(f"API error: {err.response.text if err.response else err}")
            except Exception as err:
                st.error(f"Failed to create story: {err}")

    active_id = st.session_state.get("active_new_story_id")
    if active_id:
        try:
            detail = api_get(api_url, f"/stories/{active_id}").json()
            render_story_view(api_url, detail)
        except Exception as err:
            st.error(f"Could not load story '{active_id}': {err}")

else:
    selected_id = st.session_state.get("selected_story_id")
    if selected_id:
        try:
            detail = api_get(api_url, f"/stories/{selected_id}").json()
            render_story_view(api_url, detail)
        except Exception as err:
            st.error(f"Could not load story '{selected_id}': {err}")
    else:
        st.info("Select a saved story from the sidebar or start a new one.")

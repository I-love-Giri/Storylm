"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  API_URL,
  type ChapterInfo,
  type JobStatusResponse,
  type StoryDetail,
  type StorySummary,
} from "@/lib/api";

const PIPELINE_STEPS: { key: string; label: string }[] = [
  { key: "plan_story", label: "Plan" },
  { key: "assign_voices", label: "Voices" },
  { key: "generate_chapter", label: "Write" },
  { key: "update_memory", label: "Memory" },
  { key: "create_narration", label: "Narration" },
  { key: "analyze_emotions", label: "Emotions" },
  { key: "direct_voices", label: "Direction" },
  { key: "synthesize_audio", label: "Audio" },
  { key: "advance_chapter", label: "Save" },
];

const STARTER_IDEAS = [
  "A lonely lighthouse keeper hears Morse code pulsing from beneath the ocean floor.",
  "In a floating library above the clouds, a junior archivist finds a book writing itself.",
  "Two rival chefs in Mumbai are forced to share one tiny night-market stall during monsoon.",
  "A retired detective wakes up to a letter mailed from a train station closed 40 years ago.",
];

type BackendStatus = "checking" | "online" | "waking" | "offline";
type InspectorTab = "characters" | "plan" | "memory";

function ChapterCard({
  chapter,
  storyId,
  defaultExpanded,
  audioError,
}: {
  chapter: ChapterInfo;
  storyId: string;
  defaultExpanded: boolean;
  audioError?: string;
}) {
  const [expanded, setExpanded] = useState(defaultExpanded);

  useEffect(() => {
    if (defaultExpanded) setExpanded(true);
  }, [defaultExpanded]);

  const paragraphs = useMemo(
    () =>
      chapter.text
        .split(/\n{2,}/)
        .map((p) => p.trim())
        .filter(Boolean),
    [chapter.text]
  );

  return (
    <article className="rounded-2xl border border-white/10 bg-[#12161f]/80 backdrop-blur-sm overflow-hidden transition">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="w-full flex items-center justify-between gap-4 px-6 py-4 text-left hover:bg-white/[0.03] transition cursor-pointer"
      >
        <div className="flex items-center gap-3">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-amber-500/15 text-amber-300 font-mono text-xs font-semibold border border-amber-500/20">
            {String(chapter.chapter).padStart(2, "0")}
          </span>
          <div>
            <h3 className="text-base font-medium text-zinc-100">
              Chapter {chapter.chapter}
            </h3>
            <p className="text-xs text-zinc-500">
              {chapter.has_audio ? "Text + narrated audio ready" : "Text ready"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {chapter.has_audio && (
            <span className="rounded-full bg-emerald-500/10 border border-emerald-500/25 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
              Audio
            </span>
          )}
          <span className="text-zinc-500 text-sm">
            {expanded ? "Hide" : "Read"}
          </span>
        </div>
      </button>

      {expanded && (
        <div className="border-t border-white/5 px-6 pb-6 pt-5 space-y-5">
          {chapter.has_audio && chapter.audio_url ? (
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.06] p-4">
              <p className="text-xs uppercase tracking-wider text-amber-300/90 font-medium mb-2">
                Narrated Audio
              </p>
              <audio
                key={`${storyId}-${chapter.chapter}`}
                controls
                preload="none"
                src={api.audioUrl(chapter.audio_url)}
                className="w-full h-10"
              />
            </div>
          ) : audioError ? (
            <div className="rounded-xl border border-rose-500/25 bg-rose-500/10 p-3.5 text-xs text-rose-200">
              <span className="font-semibold">Audio issue:</span>{" "}
              <code className="font-mono break-all">{audioError}</code>
            </div>
          ) : (
            <p className="text-xs text-zinc-500 italic">
              No audio file was generated for this chapter.
            </p>
          )}

          <div className="font-serif text-[1.08rem] leading-[1.85] text-zinc-200 space-y-4 max-w-[68ch]">
            {paragraphs.map((para, idx) => (
              <p key={idx} className="whitespace-pre-line">
                {para}
              </p>
            ))}
          </div>
        </div>
      )}
    </article>
  );
}

export default function StoryStudio() {
  const [backendStatus, setBackendStatus] = useState<BackendStatus>("checking");
  const [stories, setStories] = useState<StorySummary[]>([]);
  const [loadingStories, setLoadingStories] = useState(false);
  const [search, setSearch] = useState("");
  const [selectedStoryId, setSelectedStoryId] = useState<string | null>(null);
  const [storyDetail, setStoryDetail] = useState<StoryDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [idea, setIdea] = useState("");
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("characters");

  const [activeJob, setActiveJob] = useState<JobStatusResponse | null>(null);
  const [jobError, setJobError] = useState<string | null>(null);
  const [chapterErrors, setChapterErrors] = useState<Record<string, string>>(
    {}
  );
  const [memoryWarning, setMemoryWarning] = useState<string | null>(null);

  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isGenerating = activeJob?.status === "running";

  const clearPoll = () => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  useEffect(() => () => clearPoll(), []);

  const refreshStories = useCallback(async () => {
    setLoadingStories(true);
    try {
      const list = await api.listStories();
      setStories(list);
    } catch {
      // keep existing list
    } finally {
      setLoadingStories(false);
    }
  }, []);

  const loadStory = useCallback(async (storyId: string) => {
    setLoadingDetail(true);
    setJobError(null);
    setMemoryWarning(null);
    try {
      const detail = await api.getStory(storyId);
      setStoryDetail(detail);
      setSelectedStoryId(storyId);
    } catch (err) {
      setJobError(err instanceof Error ? err.message : "Could not load story.");
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  const checkBackend = useCallback(
    async (longWait = false) => {
      setBackendStatus(longWait ? "waking" : "checking");
      try {
        const res = await api.health(longWait ? 60000 : 12000);
        if (res.status === "ok") {
          setBackendStatus("online");
          void refreshStories();
          return;
        }
        setBackendStatus("offline");
      } catch (err) {
        if (
          err instanceof Error &&
          err.name === "AbortError" &&
          !longWait
        ) {
          setBackendStatus("waking");
        } else {
          setBackendStatus("offline");
        }
      }
    },
    [refreshStories]
  );

  useEffect(() => {
    void checkBackend(false);
  }, [checkBackend]);

  const pollJob = useCallback(
    (jobId: string, expectedChapter?: number) => {
      clearPoll();

      const tick = async () => {
        try {
          const job = await api.getJob(jobId);
          setActiveJob(job);

          if (job.status === "running") {
            pollTimerRef.current = setTimeout(() => {
              void tick();
            }, 2000);
            return;
          }

          if (job.status === "completed") {
            const targetId = job.result?.story_id || job.story_id;
            const chNum = job.result?.chapter || expectedChapter || 1;
            if (job.result?.audio_error && targetId) {
              setChapterErrors((prev) => ({
                ...prev,
                [`${targetId}:${chNum}`]: job.result!.audio_error!,
              }));
            }
            if (job.result?.memory_error) {
              setMemoryWarning(job.result.memory_error);
            }
            await refreshStories();
            if (targetId) {
              await loadStory(targetId);
            }
            return;
          }

          if (job.status === "failed") {
            setJobError(job.error || "Story generation failed.");
          }
        } catch (err) {
          setJobError(
            err instanceof Error ? err.message : "Lost connection to job."
          );
          setActiveJob(null);
        }
      };

      void tick();
    },
    [loadStory, refreshStories]
  );

  const handleCreateStory = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = idea.trim();
    if (!trimmed || isGenerating) return;

    setJobError(null);
    setMemoryWarning(null);
    try {
      const started = await api.createStory(trimmed);
      setActiveJob({
        job_id: started.job_id,
        status: "running",
        current_step: "Starting pipeline",
        completed_steps: [],
        story_id: started.story_id,
      });
      setIdea("");
      pollJob(started.job_id, 1);
    } catch (err) {
      setJobError(
        err instanceof Error ? err.message : "Failed to start story."
      );
    }
  };

  const handleNextChapter = async () => {
    if (!storyDetail || isGenerating) return;
    setJobError(null);
    setMemoryWarning(null);
    try {
      const started = await api.generateNextChapter(storyDetail.story_id);
      setActiveJob({
        job_id: started.job_id,
        status: "running",
        current_step: "Starting next chapter",
        completed_steps: [],
        story_id: storyDetail.story_id,
      });
      pollJob(started.job_id, storyDetail.next_chapter);
    } catch (err) {
      setJobError(
        err instanceof Error ? err.message : "Failed to start next chapter."
      );
    }
  };

  const filteredStories = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return stories;
    return stories.filter(
      (s) =>
        s.title.toLowerCase().includes(q) ||
        s.genre.toLowerCase().includes(q) ||
        s.story_id.toLowerCase().includes(q)
    );
  }, [search, stories]);

  const statusMeta = {
    checking: {
      dot: "bg-amber-400 animate-pulse",
      text: "Connecting...",
      tone: "text-amber-200 border-amber-500/30 bg-amber-500/10",
    },
    waking: {
      dot: "bg-amber-400 animate-pulse",
      text: "Waking Render...",
      tone: "text-amber-200 border-amber-500/30 bg-amber-500/10",
    },
    online: {
      dot: "bg-emerald-400",
      text: "Backend online",
      tone: "text-emerald-200 border-emerald-500/30 bg-emerald-500/10",
    },
    offline: {
      dot: "bg-rose-400",
      text: "Offline",
      tone: "text-rose-200 border-rose-500/30 bg-rose-500/10",
    },
  }[backendStatus];

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Mobile Header */}
      <div className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-white/10 bg-[#0d1017]/90 backdrop-blur sticky top-0 z-30">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setSidebarOpen((v) => !v)}
            className="rounded-lg border border-white/10 px-2.5 py-1.5 text-xs text-zinc-200 hover:bg-white/5"
          >
            {sidebarOpen ? "Close" : "Library"}
          </button>
          <span className="font-semibold tracking-tight text-zinc-100">
            StoryLM
          </span>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusMeta.tone}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${statusMeta.dot}`} />
          {statusMeta.text}
        </span>
      </div>

      {/* Sidebar */}
      <aside
        className={`${
          sidebarOpen ? "flex" : "hidden"
        } lg:flex lg:w-80 lg:shrink-0 flex-col border-r border-white/10 bg-[#0d1017]/95 lg:h-screen lg:sticky lg:top-0`}
      >
        <div className="p-5 border-b border-white/10 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-xl font-semibold tracking-tight text-white">
                Story<span className="text-amber-400">LM</span>
              </h1>
              <p className="text-xs text-zinc-500">AI Story & Audio Studio</p>
            </div>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusMeta.tone}`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${statusMeta.dot}`} />
              {statusMeta.text}
            </span>
          </div>

          {backendStatus !== "online" && backendStatus !== "checking" && (
            <button
              type="button"
              onClick={() => void checkBackend(true)}
              className="w-full rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs font-medium text-amber-200 hover:bg-amber-500/20 transition cursor-pointer"
            >
              {backendStatus === "waking"
                ? "Waking up Render (up to 60s)..."
                : "Wake up / Retry backend"}
            </button>
          )}

          <button
            type="button"
            onClick={() => {
              setSelectedStoryId(null);
              setStoryDetail(null);
              setJobError(null);
              setMemoryWarning(null);
              setSidebarOpen(false);
            }}
            className="w-full rounded-xl bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold text-sm py-2.5 transition cursor-pointer"
          >
            + New Story
          </button>
        </div>

        <div className="p-4 border-b border-white/5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase tracking-wider text-zinc-500 font-medium">
              Saved Library ({stories.length})
            </span>
            <button
              type="button"
              onClick={() => void refreshStories()}
              className="text-xs text-zinc-400 hover:text-amber-300 transition cursor-pointer"
            >
              {loadingStories ? "Loading..." : "Refresh"}
            </button>
          </div>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search stories..."
            className="w-full rounded-lg border border-white/10 bg-white/[0.03] px-3 py-1.5 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-amber-500/50"
          />
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-1.5">
          {filteredStories.length === 0 ? (
            <p className="px-3 py-6 text-center text-xs text-zinc-600">
              {backendStatus === "online"
                ? "No saved stories yet. Start your first one!"
                : "Connect to backend to browse saved stories."}
            </p>
          ) : (
            filteredStories.map((story) => {
              const active = story.story_id === selectedStoryId;
              return (
                <button
                  key={story.story_id}
                  type="button"
                  onClick={() => {
                    void loadStory(story.story_id);
                    setSidebarOpen(false);
                  }}
                  className={`w-full text-left rounded-xl px-3.5 py-3 border transition cursor-pointer ${
                    active
                      ? "border-amber-500/40 bg-amber-500/10"
                      : "border-transparent hover:border-white/10 hover:bg-white/[0.03]"
                  }`}
                >
                  <p className="text-sm font-medium text-zinc-100 truncate">
                    {story.title}
                  </p>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-zinc-500">
                    <span className="truncate">{story.genre}</span>
                    <span>•</span>
                    <span>{story.chapter_count} ch</span>
                    {story.audio_count > 0 && (
                      <>
                        <span>•</span>
                        <span className="text-emerald-400">
                          {story.audio_count} audio
                        </span>
                      </>
                    )}
                  </div>
                </button>
              );
            })
          )}
        </div>

        <div className="p-3 border-t border-white/5 text-[10px] text-zinc-600 truncate font-mono">
          API: {API_URL}
        </div>
      </aside>

      {/* Main Workspace */}
      <main className="flex-1 min-w-0 px-5 py-8 lg:px-10 lg:py-10 max-w-6xl mx-auto w-full space-y-6">
        {/* Live Pipeline Status */}
        {activeJob && activeJob.status === "running" && (
          <section className="rounded-2xl border border-amber-500/30 bg-amber-500/[0.06] p-5 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="h-2.5 w-2.5 rounded-full bg-amber-400 animate-ping" />
                <div>
                  <p className="text-sm font-medium text-amber-100">
                    {activeJob.current_step || "Running pipeline..."}
                  </p>
                  <p className="text-xs text-amber-300/70">
                    Multi-step LangGraph pipeline is writing and narrating your
                    chapter.
                  </p>
                </div>
              </div>
              <span className="font-mono text-xs text-amber-300/80">
                {activeJob.completed_steps.length}/{PIPELINE_STEPS.length}
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {PIPELINE_STEPS.map((step) => {
                const done = activeJob.completed_steps.includes(step.key);
                return (
                  <span
                    key={step.key}
                    className={`rounded-full px-3 py-1 text-xs font-medium border transition ${
                      done
                        ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-200"
                        : "border-white/10 bg-white/[0.03] text-zinc-500"
                    }`}
                  >
                    {done ? "✓ " : ""}
                    {step.label}
                  </span>
                );
              })}
            </div>
          </section>
        )}

        {jobError && (
          <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 px-5 py-4 text-sm text-rose-200 flex items-start justify-between gap-4">
            <p className="break-words">{jobError}</p>
            <button
              type="button"
              onClick={() => setJobError(null)}
              className="text-xs text-rose-300 hover:text-white shrink-0 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {memoryWarning && (
          <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 px-5 py-3 text-xs text-amber-200">
            Memory update warning: {memoryWarning}
          </div>
        )}

        {/* Loading Story Detail */}
        {loadingDetail ? (
          <div className="py-24 text-center text-sm text-zinc-500 animate-pulse">
            Loading story from library...
          </div>
        ) : storyDetail ? (
          /* Story Detail / Reader View */
          <div className="grid grid-cols-1 xl:grid-cols-[1fr_320px] gap-8 items-start">
            <div className="space-y-6 min-w-0">
              <header className="space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-0.5 text-xs font-medium text-amber-200">
                    {storyDetail.story_plan.genre || "Story"}
                  </span>
                  {storyDetail.story_plan.setting && (
                    <span className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-0.5 text-xs text-zinc-400">
                      {storyDetail.story_plan.setting}
                    </span>
                  )}
                </div>

                <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
                  <h2 className="text-3xl sm:text-4xl font-serif font-medium tracking-tight text-white">
                    {storyDetail.story_plan.title || storyDetail.story_id}
                  </h2>
                  <button
                    type="button"
                    disabled={isGenerating || backendStatus !== "online"}
                    onClick={() => void handleNextChapter()}
                    className="shrink-0 rounded-xl bg-amber-500 hover:bg-amber-400 disabled:opacity-50 disabled:cursor-not-allowed text-zinc-950 font-semibold text-sm px-5 py-2.5 transition cursor-pointer"
                  >
                    {isGenerating
                      ? "Generating..."
                      : `Generate Chapter ${storyDetail.next_chapter}`}
                  </button>
                </div>
              </header>

              <div className="space-y-4">
                {storyDetail.chapters.map((ch) => (
                  <ChapterCard
                    key={`${storyDetail.story_id}-${ch.chapter}`}
                    chapter={ch}
                    storyId={storyDetail.story_id}
                    defaultExpanded={ch.chapter === storyDetail.chapters.length}
                    audioError={
                      chapterErrors[`${storyDetail.story_id}:${ch.chapter}`]
                    }
                  />
                ))}
              </div>
            </div>

            {/* Right Inspector */}
            <aside className="rounded-2xl border border-white/10 bg-[#12161f]/80 backdrop-blur-sm overflow-hidden xl:sticky xl:top-8">
              <div className="grid grid-cols-3 border-b border-white/10 text-xs font-medium">
                {(
                  [
                    { id: "characters", label: "Cast" },
                    { id: "plan", label: "Plan" },
                    { id: "memory", label: "Memory" },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setInspectorTab(tab.id)}
                    className={`py-3 transition cursor-pointer ${
                      inspectorTab === tab.id
                        ? "text-amber-300 bg-amber-500/10 border-b-2 border-amber-400"
                        : "text-zinc-500 hover:text-zinc-200"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <div className="p-4 max-h-[70vh] overflow-y-auto space-y-3">
                {inspectorTab === "characters" &&
                  (storyDetail.characters.length === 0 ? (
                    <p className="text-xs text-zinc-500">No characters yet.</p>
                  ) : (
                    storyDetail.characters.map((char, idx) => (
                      <div
                        key={char.name || idx}
                        className="rounded-xl border border-white/5 bg-white/[0.02] p-3 space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium text-zinc-100">
                            {char.name || "Unknown"}
                          </span>
                          {char.role && (
                            <span className="text-[10px] uppercase tracking-wider text-zinc-500">
                              {char.role}
                            </span>
                          )}
                        </div>
                        {char.voice_id && (
                          <p className="font-mono text-[11px] text-amber-300/90">
                            {char.voice_id}
                          </p>
                        )}
                        {char.description && (
                          <p className="text-xs text-zinc-400 leading-relaxed">
                            {char.description}
                          </p>
                        )}
                      </div>
                    ))
                  ))}

                {inspectorTab === "plan" && (
                  <pre className="text-[11px] font-mono text-zinc-300 whitespace-pre-wrap break-words leading-relaxed">
                    {JSON.stringify(storyDetail.story_plan, null, 2)}
                  </pre>
                )}

                {inspectorTab === "memory" &&
                  (storyDetail.memory ? (
                    <pre className="text-[11px] font-mono text-zinc-300 whitespace-pre-wrap break-words leading-relaxed">
                      {JSON.stringify(storyDetail.memory, null, 2)}
                    </pre>
                  ) : (
                    <p className="text-xs text-zinc-500">
                      No character memory recorded yet.
                    </p>
                  ))}
              </div>
            </aside>
          </div>
        ) : (
          /* New Story Composer View */
          <section className="max-w-2xl mx-auto py-10 lg:py-20 space-y-8">
            <div className="space-y-3 text-center">
              <span className="inline-flex items-center rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-200">
                Multi-chapter AI fiction + voice narration
              </span>
              <h2 className="text-4xl sm:text-5xl font-serif font-medium tracking-tight text-white">
                What story should we tell?
              </h2>
              <p className="text-sm sm:text-base text-zinc-400 max-w-lg mx-auto">
                Pitch a premise. StoryLM plans your cast, remembers every plot
                thread across chapters, and directs expressive audio narration.
              </p>
            </div>

            <form
              onSubmit={(e) => void handleCreateStory(e)}
              className="rounded-2xl border border-white/10 bg-[#12161f]/90 p-5 space-y-4 shadow-2xl shadow-black/40"
            >
              <textarea
                rows={4}
                value={idea}
                onChange={(e) => setIdea(e.target.value)}
                placeholder="e.g., A lonely lighthouse keeper hears Morse code pulsing from beneath the sea..."
                className="w-full resize-none rounded-xl border border-white/10 bg-[#0b0d12] px-4 py-3 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-amber-500/50"
              />
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs text-zinc-500">
                  {backendStatus === "online"
                    ? "Ready to generate"
                    : backendStatus === "waking"
                    ? "Render backend is waking up..."
                    : "Waiting for backend connection"}
                </span>
                <button
                  type="submit"
                  disabled={
                    !idea.trim() ||
                    isGenerating ||
                    backendStatus !== "online"
                  }
                  className="rounded-xl bg-amber-500 hover:bg-amber-400 disabled:opacity-40 disabled:cursor-not-allowed text-zinc-950 font-semibold text-sm px-5 py-2.5 transition cursor-pointer"
                >
                  {isGenerating
                    ? "Generating..."
                    : "Create Story & Chapter 1"}
                </button>
              </div>
            </form>

            <div className="space-y-2.5">
              <p className="text-xs uppercase tracking-wider text-zinc-500 text-center">
                Or start from an idea
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {STARTER_IDEAS.map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={() => setIdea(sample)}
                    className="text-left rounded-xl border border-white/10 bg-white/[0.02] hover:bg-white/[0.06] hover:border-amber-500/30 p-3.5 text-xs text-zinc-300 leading-relaxed transition cursor-pointer"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

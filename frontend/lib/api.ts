export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export interface StorySummary {
  story_id: string;
  title: string;
  genre: string;
  chapter_count: number;
  audio_count: number;
  has_memory: boolean;
}

export interface ChapterInfo {
  chapter: number;
  text: string;
  has_audio: boolean;
  audio_url: string | null;
}

export interface CharacterInfo {
  name?: string;
  role?: string;
  description?: string;
  voice_id?: string;
  [key: string]: unknown;
}

export interface StoryPlan {
  title?: string;
  genre?: string;
  setting?: string;
  premise?: string;
  summary?: string;
  [key: string]: unknown;
}

export interface StoryDetail {
  story_id: string;
  story_plan: StoryPlan;
  characters: CharacterInfo[];
  memory: Record<string, unknown>[] | null;
  next_chapter: number;
  chapters: ChapterInfo[];
}

export interface ChapterRunResult {
  story_id: string;
  chapter: number;
  next_chapter: number;
  story: string;
  memory_error?: string | null;
  audio_url?: string | null;
  audio_error?: string | null;
}

export interface JobStartResponse {
  job_id: string;
  status: string;
  story_id?: string | null;
}

export interface JobStatusResponse {
  job_id: string;
  status: "running" | "completed" | "failed" | string;
  current_step?: string | null;
  completed_steps: string[];
  story_id?: string | null;
  result?: ChapterRunResult | null;
  error?: string | null;
}

async function fetchJson<T>(
  path: string,
  options?: RequestInit & { timeoutMs?: number }
): Promise<T> {
  const { timeoutMs = 20000, ...rest } = options || {};
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...rest,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(rest.headers || {}),
      },
      cache: "no-store",
    });

    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const errBody = (await res.json()) as { detail?: string };
        if (errBody?.detail) detail = errBody.detail;
      } catch {
        // ignore JSON parse error
      }
      throw new Error(detail);
    }

    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  health: (timeoutMs = 15000) =>
    fetchJson<{ status: string }>("/health", { timeoutMs }),
  listStories: () => fetchJson<StorySummary[]>("/stories", { timeoutMs: 25000 }),
  getStory: (storyId: string) =>
    fetchJson<StoryDetail>(`/stories/${encodeURIComponent(storyId)}`, {
      timeoutMs: 25000,
    }),
  createStory: (story_idea: string) =>
    fetchJson<JobStartResponse>("/stories", {
      method: "POST",
      body: JSON.stringify({ story_idea }),
      timeoutMs: 30000,
    }),
  generateNextChapter: (storyId: string) =>
    fetchJson<JobStartResponse>(
      `/stories/${encodeURIComponent(storyId)}/chapters`,
      { method: "POST", timeoutMs: 30000 }
    ),
  getJob: (jobId: string) =>
    fetchJson<JobStatusResponse>(`/jobs/${encodeURIComponent(jobId)}`, {
      timeoutMs: 20000,
    }),
  audioUrl: (path: string) =>
    path.startsWith("http") ? path : `${API_URL}${path}`,
};

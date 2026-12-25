const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("aidj_token");
}

export function setToken(token: string) {
  if (typeof window !== "undefined") {
    localStorage.setItem("aidj_token", token);
  }
}

export function clearToken() {
  if (typeof window !== "undefined") {
    localStorage.removeItem("aidj_token");
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (res.status === 401 && typeof window !== "undefined" && !path.includes("/auth/login")) {
    clearToken();
    window.location.href = "/login";
    throw new Error("Phiên đăng nhập hết hạn.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Lỗi API (${res.status})`);
  }
  return data as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; owner_email: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<{ email: string; display_name: string }>("/api/auth/me"),
  overview: () => request<any>("/api/system/overview"),
  listJobs: (status = "all") => request<{ items: any[] }>(`/api/jobs?status=${encodeURIComponent(status)}&limit=50`),
  listStorageFiles: () => request<{ quota: any; files: any[] }>("/api/storage/files"),
  cleanupStorage: () => request<{ removed_files: number; freed_bytes: number }>("/api/storage/cleanup", { method: "POST" }),
  settings: () => request<any>("/api/system/settings"),
  updateSettings: (settings: Record<string, any>) =>
    request<any>("/api/system/settings", { method: "PUT", body: JSON.stringify({ settings }) }),
  cancelJob: (jobId: string) => request<any>(`/api/jobs/${jobId}/cancel`, { method: "POST" }),
  retryJob: (jobId: string) => request<any>(`/api/jobs/${jobId}/retry`, { method: "POST" }),
  getJob: (jobId: string) => request<any>(`/api/jobs/${jobId}`),
  renderTimeline: (payload: Record<string, any>) =>
    request<{ job_id: string; status: string; progress: number; result?: any; error_message?: string }>("/api/editor/render", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listProjects: (includeArchived = false) =>
    request<{ items: any[] }>(`/api/projects?include_archived=${includeArchived}`),
  createProject: (payload: { name: string; description?: string; genre: string; target_bpm: number; target_key: string }) =>
    request<any>("/api/projects", { method: "POST", body: JSON.stringify(payload) }),
  getProject: (id: string) => request<any>(`/api/projects/${id}`),
  updateProject: (id: string, payload: Record<string, any>) =>
    request<any>(`/api/projects/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  duplicateProject: (id: string) => request<any>(`/api/projects/${id}/duplicate`, { method: "POST" }),
  deleteProject: (id: string) => request<any>(`/api/projects/${id}`, { method: "DELETE" }),
  listVersions: (id: string) => request<{ items: any[] }>(`/api/projects/${id}/versions`),
  createSnapshot: (id: string, label: string) =>
    request<any>(`/api/projects/${id}/versions`, { method: "POST", body: JSON.stringify({ label }) }),
  rollbackVersion: (id: string, versionId: string) =>
    request<any>(`/api/projects/${id}/rollback/${versionId}`, { method: "POST" }),

  listTracks: (projectId: string) => request<{ items: any[] }>(`/api/tracks/project/${projectId}`),
  uploadTrack: (projectId: string, title: string, file: File) => {
    const fd = new FormData();
    fd.append("project_id", projectId);
    fd.append("title", title);
    fd.append("file", file);
    return request<any>("/api/tracks/upload", { method: "POST", body: fd });
  },
  searchTracksByName: (query: string) =>
    request<{ items: any[] }>("/api/tracks/search-name", {
      method: "POST",
      body: JSON.stringify({ query }),
    }),
  importTrackByUrl: (projectId: string, url: string, title = "") =>
    request<any>("/api/tracks/import-url", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, url, title }),
    }),
  findCompatibleTracks: (bpm: number, musical_key: string, query = "") =>
    request<{ target_bpm: number; target_key: string; target_camelot: string; items: any[] }>("/api/tracks/find-compatible", {
      method: "POST",
      body: JSON.stringify({ bpm, musical_key, query }),
    }),
  deleteTrack: (trackId: string) => request<any>(`/api/tracks/${trackId}`, { method: "DELETE" }),

  analyzeTrack: (trackId: string, force = false) =>
    request<any>(`/api/analysis/analyze/${trackId}?force=${force}`, { method: "POST" }),
  enqueueAnalysis: (trackId: string, force = false) =>
    request<{ job_id: string; status: string }>(`/api/analysis/${trackId}/async?force=${force}`, { method: "POST" }),
  getAnalysis: (trackId: string) => request<{ analysis: any | null }>(`/api/analysis/${trackId}`),
  getRecommendations: (trackId: string) => request<any>(`/api/analysis/${trackId}/recommendations`),
  getExternalSuggestions: (trackId: string) => request<any>(`/api/analysis/${trackId}/external-suggestions`),
  overrideAnalysis: (trackId: string, payload: { bpm?: number; musical_key?: string; beat_offset_seconds?: number }) =>
    request<any>(`/api/analysis/${trackId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  getWaveform: (trackId: string, zoom = 1) => request<any>(`/api/analysis/${trackId}/waveform?zoom=${zoom}`),
  updateSegments: (analysisId: string, segments: any[]) =>
    request<any>(`/api/analysis/${analysisId}/segments`, { method: "PUT", body: JSON.stringify(segments) }),

  listStems: (trackId: string) => request<any>(`/api/stems/track/${trackId}`),
  separateStems: (trackId: string, model: "htdemucs" | "htdemucs_6s" = "htdemucs") =>
    request<any>(`/api/stems/separate/${trackId}?model=${encodeURIComponent(model)}`, { method: "POST" }),
  transformStem: (stemId: string, payload: { semitones: number; tempo_rate: number }) =>
    request<any>(`/api/stems/${stemId}/transform`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listLibrary: (params: Record<string, string> = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request<{ items: any[] }>(`/api/library${qs ? `?${qs}` : ""}`);
  },

  listGenerated: (projectId: string) => request<{ items: any[] }>(`/api/generator/project/${projectId}`),
  generateMusic: (payload: Record<string, any>) =>
    request<any>("/api/generator/generate", { method: "POST", body: JSON.stringify(payload) }),
  generatePunchyBass: (payload: Record<string, any>) =>
    request<any>("/api/generator/punchy-bass", { method: "POST", body: JSON.stringify(payload) }),

  listRemixes: (projectId: string) => request<{ items: any[] }>(`/api/remix/project/${projectId}`),
  getArrangementTemplates: () => request<{ templates: Record<string, any[]> }>("/api/remix/arrangement-templates"),
  updateRemixArrangement: (remixId: string, payload: Record<string, any>) =>
    request<any>(`/api/remix/${remixId}/arrangement`, { method: "PUT", body: JSON.stringify(payload) }),
  createRemix: (payload: Record<string, any>) =>
    request<any>("/api/remix/create", { method: "POST", body: JSON.stringify(payload) }),
  autoRemixBySongName: (payload: { project_id: string; song_name: string; target_duration_seconds?: number }) =>
    request<any>("/api/remix/auto-by-song-name", { method: "POST", body: JSON.stringify(payload) }),
  autoRemix: (project_id: string, source_track_id: string, preferred_genre?: string) =>
    request<any>("/api/remix/auto-remix", {
      method: "POST",
      body: JSON.stringify({ project_id, source_track_id, preferred_genre }),
    }),
  aiComposeRemix: (payload: Record<string, any>) =>
    request<any>("/api/remix/ai-compose", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listReferenceProfiles: () => request<{ items: any[] }>("/api/remix/reference-profiles"),
  learnReference: (project_id: string, track_id: string, profile_name: string) =>
    request<any>("/api/remix/learn-reference", {
      method: "POST",
      body: JSON.stringify({ project_id, track_id, profile_name }),
    }),
  applyReference: (project_id: string, target_track_id: string, reference_profile_id: string, name = "") =>
    request<any>("/api/remix/apply-reference", {
      method: "POST",
      body: JSON.stringify({ project_id, target_track_id, reference_profile_id, name }),
    }),

  toggleLibraryFavorite: (itemId: string) =>
    request<{ id: string; is_favorite: boolean }>(`/api/library/${itemId}/favorite`, { method: "POST" }),
  uploadLibrarySample: (formData: FormData) =>
    request<any>("/api/library/upload", { method: "POST", body: formData }),
  deleteLibraryItem: (itemId: string) =>
    request<{ deleted: boolean; id: string }>(`/api/library/${itemId}`, { method: "DELETE" }),

  evaluateMastering: (payload: Record<string, any>) =>
    request<any>("/api/mastering/evaluate", { method: "POST", body: JSON.stringify(payload) }),

  listExports: (projectId: string) => request<{ items: any[] }>(`/api/export/project/${projectId}`),
  exportAudio: (payload: Record<string, any>) =>
    request<any>("/api/export", { method: "POST", body: JSON.stringify(payload) }),
  exportAudioAsync: (payload: Record<string, any>) =>
    request<any>("/api/export/async", { method: "POST", body: JSON.stringify(payload) }),

  assistantHistory: (projectId: string, limit = 50, offset = 0) =>
    request<{ conversation_id: string | null; total: number; items: any[] }>(
      `/api/assistant/history/${projectId}?limit=${limit}&offset=${offset}`
    ),
  assistantChat: (projectId: string, prompt: string, autoExecute = false) =>
    request<any>("/api/assistant/chat", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, prompt, auto_execute: autoExecute }),
    }),
  assistantExecute: (projectId: string, actions: any[]) =>
    request<any>("/api/assistant/execute", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, actions }),
    }),
};

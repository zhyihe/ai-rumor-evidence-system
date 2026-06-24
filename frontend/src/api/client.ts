import type {
  CheckpointInfo,
  DetectionDetail,
  EvidenceReport,
  ExperimentResponse,
  ExtractedPage,
  HealthResponse,
  HistoryItem,
  LoginCodeResponse,
  ModelInfo,
  PredictPayload,
  PredictResponse,
  RumorCategory,
  RumorPage,
  SpreadSearchRequest,
  SpreadSearchResponse,
  TrendingRumor,
  VerifyLoginResponse,
} from "../types";

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
    ...options,
  });
  const text = await response.text();
  let data: unknown = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = {};
  }
  if (!response.ok) {
    const detail = data && typeof data === "object" && "detail" in data ? data.detail : "";
    const message = typeof detail === "string" && detail ? detail : text || `请求失败：${response.status}`;
    throw new Error(message);
  }
  return data as T;
}

export function getHealth() {
  return requestJson<HealthResponse>("/health");
}

export function requestLoginCode(account: string) {
  return requestJson<LoginCodeResponse>("/api/auth/request-code", {
    method: "POST",
    body: JSON.stringify({ account }),
  });
}

export function verifyLoginCode(account: string, code: string) {
  return requestJson<VerifyLoginResponse>("/api/auth/verify-code", {
    method: "POST",
    body: JSON.stringify({ account, code }),
  });
}

export function getModelInfo() {
  return requestJson<ModelInfo>("/api/model-info");
}

export function getCheckpoints() {
  return requestJson<CheckpointInfo[]>("/api/checkpoints");
}

export function selectModel(checkpointId: string) {
  return requestJson<ModelInfo>("/api/model/select", {
    method: "POST",
    body: JSON.stringify({ checkpoint_id: checkpointId }),
  });
}

export function predictRumor(payload: PredictPayload) {
  return requestJson<PredictResponse>("/api/predict", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function searchSpread(payload: SpreadSearchRequest) {
  return requestJson<SpreadSearchResponse>("/api/search-spread", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

async function requestText(url: string): Promise<string> {
  const response = await fetch(url);
  const text = await response.text();
  if (!response.ok) {
    throw new Error(text || `Request failed: ${response.status}`);
  }
  return text;
}

export function evaluateEvidence(payload: {
  title?: string;
  content?: string;
  text?: string;
  limit?: number;
  weibo_check?: boolean;
  official_web_check?: boolean;
  xhs_check?: boolean;
  douyin_check?: boolean;
  all_platform_check?: boolean;
  all_evidence_check?: boolean;
  max_weibo_queries?: number;
  max_weibo_results_per_query?: number;
  max_official_web_queries?: number;
  max_official_web_results_per_query?: number;
  official_web_search_types?: string;
  max_xhs_queries?: number;
  max_xhs_results_per_query?: number;
  max_douyin_queries?: number;
  max_douyin_results_per_query?: number;
}) {
  return requestJson<EvidenceReport>("/api/evidence/evaluate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getEvidenceReportText(format: "markdown" | "json" = "markdown") {
  return requestText(`/api/evidence/report?format=${encodeURIComponent(format)}`);
}

export function getHistory(limit = 30, account = "") {
  const params = new URLSearchParams({ limit: String(limit) });
  if (account) {
    params.set("account", account);
  }
  return requestJson<HistoryItem[]>(`/api/history?${params.toString()}`);
}

export function getExperiments() {
  return requestJson<ExperimentResponse>("/api/experiments");
}

export function getRumorCategories() {
  return requestJson<RumorCategory[]>("/api/rumor-categories");
}

export function getTrendingRumors(limit = 30) {
  return requestJson<TrendingRumor[]>(`/api/trending-rumors?limit=${limit}`);
}

export function getRumors(category = "全部", limit = 10, page = 1) {
  if (category === "全部") {
    return requestJson<RumorPage>(`/api/rumors?limit=${limit}&page=${page}`);
  }
  return requestJson<RumorPage>(`/api/rumors?category=${encodeURIComponent(category)}&limit=${limit}&page=${page}`);
}

export function extractUrl(url: string) {
  return requestJson<ExtractedPage>("/api/extract-url", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

export function getDetection(id: number, account = "") {
  const query = account ? `?account=${encodeURIComponent(account)}` : "";
  return requestJson<DetectionDetail>(`/api/history/${id}${query}`);
}

export async function deleteDetection(id: number, account = "") {
  const query = account ? `?account=${encodeURIComponent(account)}` : "";
  await requestJson<{ ok: boolean }>(`/api/history/${id}${query}`, { method: "DELETE" });
}

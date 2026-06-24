export type PredictionLabel = "事实" | "谣言" | "浜嬪疄" | "璋ｈ█";

export interface PredictPayload {
  title: string;
  content: string;
  hashtag: string;
  platform: string;
  comments: string[];
  social_stats: Record<string, number>;
  pic_url?: string;
  user_account?: string;
}

export interface PredictResponse {
  id: number;
  prediction: PredictionLabel;
  probabilities: Partial<Record<PredictionLabel, number>>;
  confidence: number;
  checkpoint: string;
  model: string;
  inference_ms: number;
  input_hash: string;
  input_chars: number;
  input_comments_count: number;
  warnings: string[];
}

export interface SpreadSearchRequest {
  title: string;
  content: string;
  platforms?: string[];
  limit?: number;
}

export interface SpreadSearchResult {
  title: string;
  url: string;
  platform: string;
  snippet: string;
  similarity: number;
  source: string;
  crawlable: boolean;
  publish_time?: string;
  publish_ts?: number;
}

export interface SpreadSearchResponse {
  query: string;
  searched_domains: string[];
  count: number;
  timeline?: SpreadSearchResult[];
  results: SpreadSearchResult[];
}

export interface EvidenceCoreFacts {
  subjects: string[];
  times: string[];
  locations: string[];
  quoted_claims?: string[];
  claim_sentences: string[];
  claim_category?: {
    category?: string;
    label?: string;
    confidence?: number;
    primary_sources?: string[];
  };
}

export interface EvidenceMatch {
  evidence_id?: string;
  rumor_id?: string;
  source_type: string;
  source_dataset?: string;
  platform: string;
  title: string;
  claim_text: string;
  url: string;
  label?: string;
  stance?: string;
  credibility?: string;
  publish_time?: string;
  check_time?: string;
  similarity: number;
  vector_similarity?: number;
  snippet: string;
}

export interface EvidenceReport {
  query: string;
  core_facts: EvidenceCoreFacts;
  decision_path?: string;
  rumor_score: number;
  rumor_risk: string;
  history_max_similarity?: number;
  vector_max_similarity?: number;
  ai_generation_score?: number;
  ai_generation_risk?: string;
  component_scores?: Record<string, number>;
  reasons: string[];
  evidence_count?: number;
  matched_evidence?: EvidenceMatch[];
  matched_historical_rumors?: EvidenceMatch[];
  matched_vector_rumors?: EvidenceMatch[];
  risk_assessment?: {
    final_rumor_score: number;
    final_rumor_risk: string;
    ai_generation_risk_score?: number;
    claim_category?: {
      category?: string;
      label?: string;
      confidence?: number;
    };
    risk_reasons?: string[];
    evidence_signals?: Array<Record<string, unknown>>;
    platform_status?: Record<string, Record<string, unknown>>;
  };
  api_summary?: {
    final_rumor_score: number;
    final_rumor_risk: string;
    claim_category?: string;
    claim_category_label?: string;
    decision_path?: string;
    history_max_similarity?: number;
    vector_max_similarity?: number;
    ai_generation_risk_score?: number;
    risk_reasons?: string[];
    platforms?: Record<string, Record<string, unknown> | null>;
  };
  report_paths?: {
    json_report?: string;
    evidence_summary?: string;
  };
  method: string;
}

export interface HistoryItem {
  id: number;
  title: string;
  prediction: PredictionLabel;
  real_probability: number;
  fake_probability: number;
  confidence: number;
  model: string;
  account?: string;
  created_at: string;
}

export interface DetectionDetail extends HistoryItem {
  content: string;
  hashtag: string;
  comments: string[];
  social_stats: Record<string, number>;
  checkpoint: string;
}

export interface HealthResponse {
  ok: boolean;
  checkpoint_exists: boolean;
  checkpoint: string;
  model: string;
  model_loaded: boolean;
}

export interface ModelInfo {
  model: string;
  checkpoint: string;
  checkpoint_id: string;
  checkpoint_exists: boolean;
  device: string | null;
  loaded: boolean;
  max_length: number;
  max_comments: number;
}

export interface CheckpointInfo {
  id: string;
  name: string;
  path: string;
  model: string;
  pretrained: string;
  mode: string;
  seed: number | null;
  max_length: number | null;
  comment_max_length: number | null;
  max_comments: number | null;
  size_mb: number;
  modified_at: number;
}

export interface ExperimentRow {
  source_file: string;
  model: string;
  mode: string;
  test_data: string;
  n: number;
  train_n: number;
  accuracy_mean: number;
  accuracy_std: number;
  macro_f1_mean: number;
  macro_f1_std: number;
  best_val_macro_f1: number | null;
}

export interface ExperimentFileInfo {
  model: string;
  filename: string;
  exists: boolean;
  size: number;
}

export interface ExperimentSummary {
  best_overall: ExperimentRow | null;
  models: string[];
  modes: string[];
  test_data: string[];
}

export interface ExperimentResponse {
  files: ExperimentFileInfo[];
  summary: ExperimentSummary;
  rows: ExperimentRow[];
}

export interface RumorCategory {
  name: string;
  count: number;
}

export interface RumorItem {
  news_id: string;
  title: string;
  content: string;
  hashtag: string;
  label: string;
  platform: string;
  publish_time: string;
  url: string;
}

export type TrendingRumor = RumorItem;

export interface RumorPage {
  category: string;
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  items: RumorItem[];
}

export interface ExtractedPage {
  url: string;
  title: string;
  content: string;
  site?: string;
  images?: string[];
  comments?: string[];
  social_stats?: Record<string, number>;
  model_payload?: PredictPayload & {
    source_url?: string;
    author?: string;
  };
  source?: string;
  matched_news_id?: string;
  label?: string;
  hashtag?: string;
  warning?: string;
  cache_hit?: boolean;
  extract_ms?: number;
}

export interface LoginCodeResponse {
  account: string;
  sent: boolean;
  expires_in: number;
  warning?: string;
  dev_code?: string;
}

export interface VerifyLoginResponse {
  ok: boolean;
  account: string;
  login_at: string;
}

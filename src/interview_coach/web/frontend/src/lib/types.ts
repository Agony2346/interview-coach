export interface Task {
  id: string
  target_role: string
  company: string
  city: string
  level: string
  interview_type: string
  jd: string
  resume_summary: string
  difficulty: string
  question_count: number
  language: string
  status: string
  error: string
  created_at: string
  updated_at: string
  counts?: TaskCounts
}

export interface TaskCounts {
  sources: number
  questions: number
  resolved: number
  evaluated: number
}

export interface Source {
  id: string
  kind: string
  canonical_url: string
  title: string
  published_at: string
  content_hash: string
  raw_text: string
  quality_score: number
  rights_note: string
  collected_at: string
}

export interface Question {
  id: string
  ordinal: number
  round: string
  prompt: string
  topic: string
  difficulty: string
  dimensions: Record<string, number>
  expected_signals: string[]
  source_ids: string[]
  status: string
}

export interface DimensionScore {
  score: number
  evidence: string
}

export interface Evaluation {
  id: string
  question_id: string
  answer_id: string
  score: number
  dimensions: Record<string, DimensionScore>
  missing: string[]
  improvement: string
  model_answer_outline: string[]
  insufficient_evidence: boolean
  model: string
  created_at: string
}

export interface ReviewItem {
  question_id: string
  prompt: string
  score: number
  missing: string[]
  improvement: string
}

export interface PracticeItem {
  day: string
  focus: string
  task: string
  acceptance: string
}

export interface Report {
  id: string
  task_id: string
  overall_score: number
  role_fit: string
  dimensions: Record<string, number>
  strengths: string[]
  weaknesses: string[]
  review: ReviewItem[]
  coverage: { topic: string; covered: boolean; source_ids: string[] }[]
  practice_plan: PracticeItem[]
  model: string
  prompt_version: string
  used_ai: boolean
  created_at: string
}

export interface OpSnapshot {
  id: string
  kind: string
  status: 'running' | 'succeeded' | 'failed' | 'cancelled'
  summary: Record<string, unknown>
  started_at: string
  finished_at: string | null
  result: Record<string, unknown> | null
  error: string | null
  error_type: string | null
}

export interface OpsState {
  current: OpSnapshot | null
  last: OpSnapshot | null
}

export interface NowcoderStatus {
  ok: boolean
  runtime: { running: boolean; connected?: boolean; chrome_port?: number | null; sessions?: number | null }
  login: { logged_in: boolean; page_url?: string } | null
  error?: string
}

export interface AiConfigView {
  mode: string
  model: string
  base_url: string
  api_key_masked: string
  has_api_key?: boolean
  timeout_seconds: number
  retries: number
}

export interface JobPosting {
  platform: string
  url: string
  title: string
  company: string
  city: string
  salary: string
  experience: string
  education: string
  jd: string
  warnings: string[]
}

export interface SuggestedCandidate {
  title: string
  url: string
  score: number
  queries: string[]
}

export interface SuggestResult {
  queries: string[]
  candidates: SuggestedCandidate[]
  query_errors: { query: string; error: string }[]
  used_ai: boolean
}

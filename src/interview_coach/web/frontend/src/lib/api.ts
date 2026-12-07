import type {
  AiConfigView,
  Evaluation,
  JobPosting,
  NowcoderStatus,
  OpsState,
  OpSnapshot,
  Question,
  Report,
  Source,
  Task,
  TaskCounts,
} from './types'

export class ApiError extends Error {
  status: number
  errorType: string

  constructor(status: number, message: string, errorType: string) {
    super(message)
    this.status = status
    this.errorType = errorType
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 30_000)
  try {
    const res = await fetch(path, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      cache: 'no-store',
      signal: controller.signal,
    })
    const data = await res.json()
    if (!res.ok || data.ok === false) {
      throw new ApiError(res.status, data.error || `请求失败 (${res.status})`, data.error_type || 'error')
    }
    return data as T
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  health: () => request<{ ai_mode: string; ai_model: string }>('GET', '/api/health'),
  state: () => request<{ tasks: Task[]; ops: OpsState }>('GET', '/api/state'),
  ops: () => request<OpsState>('GET', '/api/ops'),
  task: (id: string) => request<{ task: Task; counts: TaskCounts }>('GET', `/api/tasks/${id}`),
  sources: (id: string) => request<{ sources: Source[] }>('GET', `/api/tasks/${id}/sources`),
  blueprint: (id: string) =>
    request<{ task_status: string; questions: Question[] }>('GET', `/api/tasks/${id}/blueprint`),
  question: (id: string) =>
    request<{ question: Question | null }>('GET', `/api/tasks/${id}/question`),
  report: (id: string) => request<{ report: Report }>('GET', `/api/tasks/${id}/report`),
  reportMdUrl: (id: string) => `/api/tasks/${id}/report.md`,
  nowcoderStatus: () => request<NowcoderStatus>('GET', '/api/nowcoder/status'),
  aiConfig: () => request<{ config: AiConfigView }>('GET', '/api/config/ai'),
  saveAiConfig: (body: Record<string, unknown>) =>
    request<{ config: AiConfigView }>('POST', '/api/config/ai', body),
  testAiConfig: (body: Record<string, unknown>) =>
    request<{ message: string }>('POST', '/api/config/ai/test', body),

  jobParse: (url: string) => request<{ posting: JobPosting }>('POST', '/api/jobs/parse', { url }),
  previewTask: (body: Record<string, unknown>) =>
    request<{ ok: boolean; errors: string[]; preview: Record<string, unknown> }>('POST', '/api/tasks/preview', body),
  createTask: (body: Record<string, unknown>) =>
    request<{ task: Task }>('POST', '/api/tasks', { ...body, confirm: true }),
  approve: (id: string) => request<{ question: Question }>('POST', `/api/tasks/${id}/blueprint/approve`, { confirm: true }),
  skip: (id: string) => request('POST', `/api/tasks/${id}/skip`, {}),
  remove: (id: string) => request('POST', `/api/tasks/${id}/delete`, { ack: 'DELETE' }),
  backup: () => request<{ path: string }>('POST', '/api/backup', {}),
  exportTask: (id: string, anonymize: boolean) =>
    request<Record<string, unknown>>('POST', `/api/tasks/${id}/export`, { anonymize }),

  opImport: (id: string, sources: { text: string; title?: string }[]) =>
    request<{ op: OpSnapshot }>('POST', '/api/ops/import', { task_id: id, sources }),
  opSuggest: (id: string) => request<{ op: OpSnapshot }>('POST', '/api/ops/suggest', { task_id: id }),
  opSmartPrepare: (id: string, urls: string[]) =>
    request<{ op: OpSnapshot }>('POST', '/api/ops/smart-prepare', { task_id: id, urls, confirm: true }),
  opCollect: (id: string, body: Record<string, unknown>) =>
    request<{ op: OpSnapshot }>('POST', '/api/ops/nowcoder-collect', { task_id: id, confirm: true, ...body }),
  opPrepare: (id: string) => request<{ op: OpSnapshot }>('POST', '/api/ops/prepare', { task_id: id }),
  opAnswer: (id: string, text: string) =>
    request<{ op: OpSnapshot }>('POST', '/api/ops/answer', { task_id: id, text }),
  opFinish: (id: string, complete = true) =>
    request<{ op: OpSnapshot }>('POST', '/api/ops/finish', { task_id: id, complete }),
  opCancel: () => request('POST', '/api/ops/cancel', {}),
  nowcoderLogin: () => request<{ login_url: string }>('POST', '/api/nowcoder/login', {}),
}

export type { Evaluation }

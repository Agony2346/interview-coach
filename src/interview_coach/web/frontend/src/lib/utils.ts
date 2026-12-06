import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export const DIMENSION_LABELS: Record<string, string> = {
  knowledge: '知识',
  problem_solving: '问题解决',
  evidence: '证据',
  communication: '表达',
  role_fit: '岗位匹配',
}

export const STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  sourcing: '导入中',
  sources_ready: '来源就绪',
  blueprint_ready: '待确认题单',
  interviewing: '面试中',
  paused: '已暂停',
  report_generating: '报告生成中',
  report_ready: '报告就绪',
  completed: '已完成',
  cancelled: '已取消',
  aborted: '已中止',
  failed: '失败',
}

export function formatTime(iso: string): string {
  if (!iso) return ''
  const date = new Date(iso)
  return date.toLocaleString('zh-CN', { hour12: false })
}

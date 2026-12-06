import { AlertCircle, CheckCircle2, Loader2, XCircle } from 'lucide-react'
import { api } from '@/lib/api'
import type { OpsState } from '@/lib/types'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'

const KIND_LABELS: Record<string, string> = {
  import: '导入面经',
  'nowcoder-collect': '牛客采集',
  prepare: '生成题单',
  answer: '评分回答',
  finish: '生成报告',
}

export function OpBanner({ ops }: { ops: OpsState }) {
  const op = ops.current ?? ops.last
  if (!op) return null
  const label = KIND_LABELS[op.kind] ?? op.kind
  return (
    <div className="mb-4 flex items-center gap-3 rounded-md border border-border bg-card px-4 py-3 text-sm">
      {op.status === 'running' && (
        <>
          <Spinner />
          <span className="flex-1">{label}进行中…（AI 调用可能需要几十秒）</span>
          <Button variant="outline" size="sm" onClick={() => api.opCancel().catch(() => undefined)}>
            取消
          </Button>
        </>
      )}
      {op.status === 'succeeded' && (
        <>
          <CheckCircle2 className="h-4 w-4 text-success" />
          <span className="flex-1">{label}完成</span>
        </>
      )}
      {op.status === 'failed' && (
        <>
          <XCircle className="h-4 w-4 text-destructive" />
          <span className="flex-1">{label}失败：{op.error}</span>
        </>
      )}
      {op.status === 'cancelled' && (
        <>
          <AlertCircle className="h-4 w-4 text-warning" />
          <span className="flex-1">{label}已取消</span>
        </>
      )}
      {op.status === 'running' && <Loader2 className="hidden" />}
    </div>
  )
}

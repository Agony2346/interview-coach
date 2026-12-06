import { useCallback, useState } from 'react'
import { Database, Download, KeyRound, Save, Trash2 } from 'lucide-react'
import { api } from '@/lib/api'
import type { AiConfigView } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'

export default function SettingsPage() {
  const fetchConfig = useCallback(() => api.aiConfig(), [])
  const { data } = usePoll(fetchConfig, 30_000)
  const config: AiConfigView | undefined = data?.config
  const [message, setMessage] = useState('')
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [taskId, setTaskId] = useState('')
  const [ack, setAck] = useState('')

  const act = async (fn: () => Promise<unknown>, okText: string) => {
    setMessage('')
    try {
      const result = await fn()
      const path = (result as { path?: string } | null)?.path
      setMessage(`${okText}${path ? `：${path}` : ''}`)
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err))
    }
  }

  return (
    <div>
      <h1 className="mb-1 text-2xl font-semibold">设置</h1>
      <p className="mb-6 text-sm text-muted-foreground">凭据只读展示；修改请编辑本地 .env 文件后重启服务。</p>
      {message && <p className="mb-4 text-sm text-muted-foreground">{message}</p>}

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="h-4 w-4" /> AI 配置（只读）
            </CardTitle>
            <CardDescription>API Key 永不发送到浏览器，只显示掩码。</CardDescription>
          </CardHeader>
          <CardContent>
            {config ? (
              <dl className="grid grid-cols-2 gap-x-8 gap-y-2 text-sm">
                <dt className="text-muted-foreground">模式</dt>
                <dd>
                  <Badge variant={config.mode === 'offline' ? 'muted' : 'success'}>{config.mode}</Badge>
                </dd>
                <dt className="text-muted-foreground">模型</dt>
                <dd>{config.model || '—'}</dd>
                <dt className="text-muted-foreground">服务地址</dt>
                <dd className="truncate">{config.base_url || '—'}</dd>
                <dt className="text-muted-foreground">API Key</dt>
                <dd className="font-mono">{config.api_key_masked || '未配置'}</dd>
                <dt className="text-muted-foreground">超时 / 重试</dt>
                <dd>{config.timeout_seconds}s / {config.retries} 次</dd>
              </dl>
            ) : (
              <p className="text-sm text-muted-foreground">加载中…</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Database className="h-4 w-4" /> 数据管理
            </CardTitle>
            <CardDescription>数据库和报告默认只存本地。删除不可恢复，建议先备份。</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => act(() => api.backup(), '备份完成')}>
              <Save className="h-4 w-4" /> 备份数据库
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                act(async () => {
                  const data = await api.exportTask(taskId || (await firstTaskId()), false)
                  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
                  const url = URL.createObjectURL(blob)
                  const link = document.createElement('a')
                  link.href = url
                  link.download = `${data.task_id ?? 'task'}.json`
                  link.click()
                  URL.revokeObjectURL(url)
                }, '导出完成')
              }
            >
              <Download className="h-4 w-4" /> 导出当前任务 JSON
            </Button>
            <Button variant="destructive" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="h-4 w-4" /> 删除任务…
            </Button>
          </CardContent>
        </Card>
      </div>

      <Dialog open={deleteOpen} onClose={() => setDeleteOpen(false)} title="删除任务（不可恢复）">
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            将彻底删除任务及其来源、回答、评分、报告和审计记录。请输入任务 ID 并键入 DELETE 确认。
          </p>
          <Input value={taskId} onChange={(event) => setTaskId(event.target.value)} placeholder="task_..." />
          <Input value={ack} onChange={(event) => setAck(event.target.value)} placeholder="键入 DELETE" />
          <Button
            variant="destructive"
            disabled={ack !== 'DELETE' || !taskId.trim()}
            onClick={async () => {
              await act(() => api.remove(taskId.trim()), '任务已删除')
              setDeleteOpen(false)
              setAck('')
            }}
          >
            永久删除
          </Button>
        </div>
      </Dialog>
    </div>
  )
}

async function firstTaskId(): Promise<string> {
  const state = await api.state()
  const first = state.tasks[0]
  if (!first) throw new Error('没有可导出的任务')
  return first.id
}

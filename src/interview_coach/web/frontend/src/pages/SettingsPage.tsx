import { useCallback, useEffect, useState } from 'react'
import { Database, Download, KeyRound, PlugZap, Save, Trash2 } from 'lucide-react'
import { api } from '@/lib/api'
import type { AiConfigView, Task } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'

const KEY_PLACEHOLDER = '留空或保持掩码 = 不修改'

export default function SettingsPage() {
  const fetchConfig = useCallback(() => api.aiConfig(), [])
  const { data: configData, refresh: refreshConfig } = usePoll(fetchConfig, 30_000)
  const fetchState = useCallback(() => api.state(), [])
  const { data: stateData } = usePoll(fetchState, 30_000)

  const [form, setForm] = useState({ mode: 'offline', base_url: '', model: '', api_key: '', timeout_seconds: 45, retries: 2 })
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [taskId, setTaskId] = useState('')
  const [ack, setAck] = useState('')

  const config: AiConfigView | undefined = configData?.config
  const tasks: Task[] = stateData?.tasks ?? []

  // Reload the form when the server config changes (e.g. after save).
  useEffect(() => {
    if (config) {
      setForm({
        mode: config.mode,
        base_url: config.base_url,
        model: config.model,
        api_key: '', // never echo the key; blank means keep
        timeout_seconds: config.timeout_seconds,
        retries: config.retries,
      })
    }
  }, [config?.api_key_masked, config?.mode, config?.model, config?.base_url, config?.timeout_seconds, config?.retries])

  const act = async (fn: () => Promise<unknown>, okText: string) => {
    setBusy(true)
    setMessage('')
    try {
      const result = (await fn()) as { path?: string; message?: string } | null
      const suffix = result?.message || (result?.path ? `：${result.path}` : '')
      setMessage(`${okText}${suffix}`)
      refreshConfig()
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <h1 className="mb-1 text-2xl font-semibold">设置</h1>
      <p className="mb-6 text-sm text-muted-foreground">
        配置写入本地 .env 文件（不会进入版本库）。API Key 只进不出：界面永远只显示掩码。
      </p>
      {message && <p className="mb-4 text-sm text-muted-foreground">{message}</p>}

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="h-4 w-4" /> AI 模型配置
            </CardTitle>
            <CardDescription>
              修改后点「测试连接」确认可用，再「保存」。保存立即生效，无需重启。
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-sm font-medium">模式</label>
                <select
                  className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                  value={form.mode}
                  onChange={(event) => setForm({ ...form, mode: event.target.value })}
                >
                  <option value="offline">offline（本地启发式）</option>
                  <option value="openai-compatible">openai-compatible</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium">模型名</label>
                <Input
                  value={form.model}
                  disabled={form.mode !== 'openai-compatible'}
                  onChange={(event) => setForm({ ...form, model: event.target.value })}
                  placeholder="如 deepseek-chat / mimo-v2.6-pro"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium">服务地址（BASE_URL）</label>
              <Input
                value={form.base_url}
                disabled={form.mode !== 'openai-compatible'}
                onChange={(event) => setForm({ ...form, base_url: event.target.value })}
                placeholder="https://api.example.com/v1"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium">
                API Key {config?.has_api_key && <Badge variant="muted">当前 {config.api_key_masked}</Badge>}
              </label>
              <Input
                type="password"
                value={form.api_key}
                disabled={form.mode !== 'openai-compatible'}
                onChange={(event) => setForm({ ...form, api_key: event.target.value })}
                placeholder={config?.has_api_key ? KEY_PLACEHOLDER : 'sk-...'}
                autoComplete="off"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-sm font-medium">超时（秒）</label>
                <Input
                  type="number"
                  min={5}
                  max={300}
                  value={form.timeout_seconds}
                  onChange={(event) => setForm({ ...form, timeout_seconds: Number(event.target.value) })}
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium">重试次数</label>
                <Input
                  type="number"
                  min={0}
                  max={5}
                  value={form.retries}
                  onChange={(event) => setForm({ ...form, retries: Number(event.target.value) })}
                />
              </div>
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                disabled={busy || form.mode !== 'openai-compatible'}
                onClick={() => act(() => api.testAiConfig(form), '测试结果：')}
              >
                <PlugZap className="h-4 w-4" /> 测试连接
              </Button>
              <Button disabled={busy} onClick={() => act(() => api.saveAiConfig(form), '已保存')}>
                <Save className="h-4 w-4" /> 保存配置
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Database className="h-4 w-4" /> 数据管理
            </CardTitle>
            <CardDescription>数据库和报告默认只保存在本地。删除不可恢复，建议先备份。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div>
              <label className="mb-1 block text-sm font-medium">选择任务</label>
              <select
                className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                value={taskId}
                onChange={(event) => setTaskId(event.target.value)}
              >
                <option value="">（默认第一个任务）</option>
                {tasks.map((task) => (
                  <option key={task.id} value={task.id}>
                    {task.target_role}｜{task.id.slice(5, 20)}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" disabled={busy} onClick={() => act(() => api.backup(), '备份完成')}>
                <Save className="h-4 w-4" /> 备份数据库
              </Button>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() =>
                  act(async () => {
                    const target = taskId || tasks[0]?.id
                    if (!target) throw new Error('没有可导出的任务')
                    const data = await api.exportTask(target, false)
                    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
                    const url = URL.createObjectURL(blob)
                    const link = document.createElement('a')
                    link.href = url
                    link.download = `${target}.json`
                    link.click()
                    URL.revokeObjectURL(url)
                  }, '导出完成')
                }
              >
                <Download className="h-4 w-4" /> 导出任务 JSON
              </Button>
              <Button variant="destructive" disabled={busy} onClick={() => setDeleteOpen(true)}>
                <Trash2 className="h-4 w-4" /> 删除任务…
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <Dialog open={deleteOpen} onClose={() => setDeleteOpen(false)} title="删除任务（不可恢复）">
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            将彻底删除任务及其来源、回答、评分、报告和审计记录。请输入任务 ID 并键入 DELETE 确认。
          </p>
          <select
            className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
            value={taskId}
            onChange={(event) => setTaskId(event.target.value)}
          >
            <option value="">选择要删除的任务…</option>
            {tasks.map((task) => (
              <option key={task.id} value={task.id}>
                {task.target_role}｜{task.id}
              </option>
            ))}
          </select>
          <Input value={ack} onChange={(event) => setAck(event.target.value)} placeholder="键入 DELETE" />
          <Button
            variant="destructive"
            disabled={ack !== 'DELETE' || !taskId}
            onClick={async () => {
              await act(() => api.remove(taskId), '任务已删除')
              setDeleteOpen(false)
              setAck('')
              setTaskId('')
            }}
          >
            永久删除
          </Button>
        </div>
      </Dialog>
    </div>
  )
}

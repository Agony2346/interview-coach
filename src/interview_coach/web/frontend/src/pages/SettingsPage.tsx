import { useCallback, useEffect, useState } from 'react'
import { Bot, CheckCircle2, Database, Download, HardDrive, KeyRound, LockKeyhole, PlugZap, RefreshCw, Save, ServerCog, ShieldCheck, Trash2 } from 'lucide-react'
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

  useEffect(() => {
    if (config) {
      setForm({
        mode: config.mode,
        base_url: config.base_url,
        model: config.model,
        api_key: '',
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

  const exportTask = async (target: string, anonymize: boolean) => {
    const data = await api.exportTask(target, anonymize)
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${target}${anonymize ? '-anonymized' : ''}.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  const selectedTask = taskId || tasks[0]?.id || ''

  return (
    <div className="space-y-7">
      <section>
        <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.17em] text-primary"><ServerCog className="h-4 w-4" /> Runtime & Data</div>
        <h1 className="text-3xl font-semibold tracking-tight">设置与数据</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">管理 AI 模型连接、本地数据备份、任务导出与删除。API Key 配置写入本地文件，界面始终只显示掩码。</p>
      </section>

      {message && (
        <div className="flex items-start gap-3 rounded-2xl border border-primary/20 bg-secondary/60 px-4 py-3 text-sm">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
          <span className="flex-1 break-all">{message}</span>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.25fr)_minmax(330px,0.75fr)]">
        <Card className="overflow-hidden">
          <div className="h-1 bg-gradient-to-r from-teal-400 via-cyan-500 to-sky-500" />
          <CardHeader className="border-b border-border/60 pb-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle className="flex items-center gap-2"><Bot className="h-4 w-4 text-primary" /> AI 训练引擎</CardTitle>
                <CardDescription className="mt-1">修改后先测试连接，再保存。配置即时生效，不用重启服务。</CardDescription>
              </div>
              <Badge variant={form.mode === 'openai-compatible' ? 'success' : 'muted'}>{form.mode === 'openai-compatible' ? '云端模型' : '离线模式'}</Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-5 pt-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-sm font-medium">运行模式</label>
                <select className="h-10 w-full rounded-xl border border-input bg-card px-3 text-sm" value={form.mode} onChange={(event) => setForm({ ...form, mode: event.target.value })}>
                  <option value="offline">offline · 本地启发式</option>
                  <option value="openai-compatible">OpenAI-compatible · 云端模型</option>
                </select>
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium">模型名</label>
                <Input value={form.model} disabled={form.mode !== 'openai-compatible'} onChange={(event) => setForm({ ...form, model: event.target.value })} placeholder="如 deepseek-chat / mimo-v2.6-pro" />
              </div>
            </div>
            <div>
              <label className="mb-1.5 block text-sm font-medium">服务地址（BASE_URL）</label>
              <Input value={form.base_url} disabled={form.mode !== 'openai-compatible'} onChange={(event) => setForm({ ...form, base_url: event.target.value })} placeholder="https://api.example.com/v1" />
            </div>
            <div>
              <div className="mb-1.5 flex items-center justify-between gap-2">
                <label className="flex items-center gap-1.5 text-sm font-medium"><KeyRound className="h-3.5 w-3.5" /> API Key</label>
                {config?.has_api_key && <Badge variant="muted">{config.api_key_masked}</Badge>}
              </div>
              <Input type="password" value={form.api_key} disabled={form.mode !== 'openai-compatible'} onChange={(event) => setForm({ ...form, api_key: event.target.value })} placeholder={config?.has_api_key ? KEY_PLACEHOLDER : 'sk-...'} autoComplete="off" />
              <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground"><LockKeyhole className="h-3 w-3" /> Key 只写入本地 .env，接口不会回传明文。</p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-sm font-medium">请求超时（秒）</label>
                <Input type="number" min={5} max={300} value={form.timeout_seconds} onChange={(event) => setForm({ ...form, timeout_seconds: Number(event.target.value) })} />
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium">失败重试次数</label>
                <Input type="number" min={0} max={5} value={form.retries} onChange={(event) => setForm({ ...form, retries: Number(event.target.value) })} />
              </div>
            </div>
            <div className="flex flex-wrap gap-2 border-t border-border/60 pt-4">
              <Button variant="outline" disabled={busy || form.mode !== 'openai-compatible'} onClick={() => act(() => api.testAiConfig(form), '测试结果：')}>
                <PlugZap className="h-4 w-4" /> 测试连接
              </Button>
              <Button disabled={busy} onClick={() => act(() => api.saveAiConfig(form), '配置已保存')}>
                <Save className="h-4 w-4" /> 保存 AI 配置
              </Button>
            </div>
          </CardContent>
        </Card>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-3"><CardTitle className="flex items-center gap-2"><ServerCog className="h-4 w-4 text-primary" /> 当前连接</CardTitle></CardHeader>
            <CardContent className="space-y-3 pt-0">
              <div className="rounded-xl bg-secondary/55 p-4">
                <div className="flex items-center gap-2 text-sm font-medium"><span className={`h-2 w-2 rounded-full ${config?.mode === 'openai-compatible' ? 'bg-emerald-500' : 'bg-slate-400'}`} /> {config?.mode === 'openai-compatible' ? '云端服务已启用' : '本地离线评估'}</div>
                <div className="mt-2 truncate text-xs text-muted-foreground">{config?.model || '无需外部模型，适合验证完整流程。'}</div>
              </div>
              <div className="flex items-center justify-between text-xs"><span className="text-muted-foreground">已保存 Key</span><span>{config?.has_api_key ? '是（已掩码）' : '否'}</span></div>
              <div className="flex items-center justify-between text-xs"><span className="text-muted-foreground">超时 / 重试</span><span>{config?.timeout_seconds ?? '—'} 秒 / {config?.retries ?? '—'} 次</span></div>
            </CardContent>
          </Card>

          <div className="rounded-2xl border border-primary/15 bg-primary/[0.06] p-4">
            <div className="flex items-center gap-2 text-sm font-semibold"><ShieldCheck className="h-4 w-4 text-primary" /> 配置安全</div>
            <p className="mt-2 text-xs leading-relaxed text-muted-foreground">API Key 不写入 SQLite、不通过 Agent Tool API 返回，也不会出现在报告或日志里。</p>
          </div>
        </aside>
      </div>

      <Card>
        <CardHeader className="border-b border-border/60 pb-5">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
            <div>
              <CardTitle className="flex items-center gap-2"><Database className="h-4 w-4 text-primary" /> 本地数据管理</CardTitle>
              <CardDescription className="mt-1">备份数据库、导出单个任务，或彻底删除本地训练记录。删除不可恢复。</CardDescription>
            </div>
            <Badge variant="muted">{tasks.length} 个任务</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-5 pt-5">
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
            <div>
              <label className="mb-1.5 block text-sm font-medium">选择任务</label>
              <select className="h-10 w-full rounded-xl border border-input bg-card px-3 text-sm" value={taskId} onChange={(event) => setTaskId(event.target.value)}>
                <option value="">默认使用最近任务</option>
                {tasks.map((task) => <option key={task.id} value={task.id}>{task.target_role}｜{task.company || '未填写公司'}｜{task.id.slice(5, 20)}</option>)}
              </select>
            </div>
            <Button variant="outline" disabled={busy} onClick={() => act(() => api.backup(), '数据库备份完成')}><HardDrive className="h-4 w-4" /> 备份完整数据库</Button>
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <Download className="h-5 w-5 text-primary" />
              <div className="mt-3 text-sm font-semibold">导出完整任务</div>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">包含 JD、来源、题目、回答、评分与报告 JSON。</p>
              <Button size="sm" variant="outline" className="mt-3" disabled={busy || !selectedTask} onClick={() => selectedTask && act(() => exportTask(selectedTask, false), '任务已导出')}>导出 JSON</Button>
            </div>
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <ShieldCheck className="h-5 w-5 text-primary" />
              <div className="mt-3 text-sm font-semibold">匿名化导出</div>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">隐去简历摘要和回答原文，适合分享结构或复核流程。</p>
              <Button size="sm" variant="outline" className="mt-3" disabled={busy || !selectedTask} onClick={() => selectedTask && act(() => exportTask(selectedTask, true), '匿名任务已导出')}>匿名导出</Button>
            </div>
            <div className="rounded-xl border border-destructive/15 bg-destructive/[0.035] p-4">
              <Trash2 className="h-5 w-5 text-destructive" />
              <div className="mt-3 text-sm font-semibold">删除任务</div>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">连来源、回答、报告和审计一起永久删除。</p>
              <Button size="sm" variant="destructive" className="mt-3" disabled={busy} onClick={() => setDeleteOpen(true)}>删除任务…</Button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-secondary/45 px-4 py-3 text-xs text-muted-foreground">
            <RefreshCw className="h-3.5 w-3.5" /> 数据默认保存在 data/interview_coach.db，报告在 data/reports/，二者都不会进入 Git。
          </div>
        </CardContent>
      </Card>

      <Dialog open={deleteOpen} onClose={() => setDeleteOpen(false)} title="删除任务（不可恢复）">
        <div className="space-y-4">
          <div className="rounded-xl border border-destructive/20 bg-destructive/5 p-4 text-sm leading-relaxed text-destructive">将彻底删除任务及其来源、回答、评分、报告和审计记录。建议先备份数据库。</div>
          <select className="h-10 w-full rounded-xl border border-input bg-card px-3 text-sm" value={taskId} onChange={(event) => setTaskId(event.target.value)}>
            <option value="">选择要删除的任务…</option>
            {tasks.map((task) => <option key={task.id} value={task.id}>{task.target_role}｜{task.id}</option>)}
          </select>
          <div>
            <label className="mb-1.5 block text-sm font-medium">键入 DELETE 确认</label>
            <Input value={ack} onChange={(event) => setAck(event.target.value)} placeholder="DELETE" />
          </div>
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
            <Trash2 className="h-4 w-4" /> 永久删除
          </Button>
        </div>
      </Dialog>
    </div>
  )
}

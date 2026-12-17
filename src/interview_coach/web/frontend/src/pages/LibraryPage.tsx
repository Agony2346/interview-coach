import { useCallback, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  FileSearch,
  FileText,
  GitBranch,
  Globe2,
  Layers3,
  LibraryBig,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Target,
} from 'lucide-react'
import { api, ApiError } from '@/lib/api'
import type { NowcoderStatus, Task } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { STATUS_LABELS, formatTime } from '@/lib/utils'

const STAGE_COPY: Record<string, string> = {
  draft: '等待导入面经',
  sourcing: '正在整理来源',
  sources_ready: '来源已就绪，等待出题',
  blueprint_ready: '题单待你确认',
  interviewing: '正在进行模拟面试',
  paused: '训练已暂停',
  report_generating: '正在生成复盘报告',
  report_ready: '训练已完成，可查看报告',
  completed: '训练已完成',
  failed: '上次操作失败，可重试',
}

function taskProgress(task: Task) {
  const total = task.counts?.questions ?? 0
  const done = task.counts?.resolved ?? 0
  return total ? Math.round((done / total) * 100) : 0
}

export default function LibraryPage() {
  const fetchState = useCallback(() => api.state(), [])
  const { data, error } = usePoll(fetchState, 5000)
  const [nowcoder, setNowcoder] = useState<NowcoderStatus | null>(null)
  const [statusBusy, setStatusBusy] = useState(false)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<'all' | 'active' | 'ready'>('all')

  const tasks: Task[] = data?.tasks ?? []
  const filtered = useMemo(() => {
    const keyword = search.trim().toLowerCase()
    return tasks.filter((task) => {
      if (filter === 'active' && ['completed', 'cancelled', 'aborted'].includes(task.status)) return false
      if (filter === 'ready' && !['sources_ready', 'blueprint_ready', 'interviewing', 'paused', 'report_ready', 'completed'].includes(task.status)) return false
      return !keyword || [task.target_role, task.company, task.city, task.status].join(' ').toLowerCase().includes(keyword)
    })
  }, [tasks, filter, search])

  const totals = tasks.reduce(
    (acc, task) => ({
      sources: acc.sources + (task.counts?.sources ?? 0),
      questions: acc.questions + (task.counts?.questions ?? 0),
      resolved: acc.resolved + (task.counts?.resolved ?? 0),
    }),
    { sources: 0, questions: 0, resolved: 0 },
  )

  const refreshNowcoder = async () => {
    setStatusBusy(true)
    try {
      setNowcoder(await api.nowcoderStatus())
    } catch {
      setNowcoder(null)
    } finally {
      setStatusBusy(false)
    }
  }

  const openLogin = async () => {
    setStatusBusy(true)
    try {
      await api.nowcoderLogin()
      setNowcoder(await api.nowcoderStatus())
    } catch (err) {
      setNowcoder((value) => value ? { ...value, error: err instanceof ApiError ? err.message : String(err) } : null)
    } finally {
      setStatusBusy(false)
    }
  }

  const resumable = tasks.filter((task) => ['blueprint_ready', 'interviewing', 'paused', 'sources_ready'].includes(task.status))
  const reportable = tasks.filter((task) => ['report_ready', 'completed'].includes(task.status))

  return (
    <div className="space-y-7">
      <section className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.17em] text-primary"><LibraryBig className="h-4 w-4" /> Knowledge & Practice</div>
          <h1 className="text-3xl font-semibold tracking-tight">面经与能力中心</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">把散落的岗位资料、真实面经、生成题目和训练成果放在同一个视图里，快速找到下一步要处理的任务。</p>
        </div>
        <Link to="/"><Button variant="outline"><Plus className="h-4 w-4" /> 新建任务</Button></Link>
      </section>

      {error && <p className="rounded-xl border border-destructive/20 bg-destructive/5 p-3 text-sm text-destructive">{error}</p>}

      <section className="grid gap-3 sm:grid-cols-3">
        <Card className="overflow-hidden">
          <div className="h-1 bg-amber-500" />
          <CardContent className="flex items-center gap-4 p-5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-500/10 text-amber-700 dark:text-amber-300"><FileText className="h-5 w-5" /></div>
            <div><div className="text-2xl font-semibold">{totals.sources}</div><div className="text-xs text-muted-foreground">本地面经来源</div></div>
          </CardContent>
        </Card>
        <Card className="overflow-hidden">
          <div className="h-1 bg-sky-500" />
          <CardContent className="flex items-center gap-4 p-5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-500/10 text-sky-700 dark:text-sky-300"><Layers3 className="h-5 w-5" /></div>
            <div><div className="text-2xl font-semibold">{totals.questions}</div><div className="text-xs text-muted-foreground">已生成训练题目</div></div>
          </CardContent>
        </Card>
        <Card className="overflow-hidden">
          <div className="h-1 bg-teal-500" />
          <CardContent className="flex items-center gap-4 p-5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-500/10 text-teal-700 dark:text-teal-300"><CheckCircle2 className="h-5 w-5" /></div>
            <div><div className="text-2xl font-semibold">{totals.resolved}</div><div className="text-xs text-muted-foreground">已回答或跳过</div></div>
          </CardContent>
        </Card>
      </section>

      <div className="grid gap-5 xl:grid-cols-[1.15fr_0.85fr]">
        <section className="space-y-4">
          <Card>
            <CardHeader className="border-b border-border/60 pb-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <CardTitle className="flex items-center gap-2"><Globe2 className="h-4 w-4 text-primary" /> 牛客面经采集</CardTitle>
                  <CardDescription className="mt-1">通过你的专用 Chrome 会话读取公开讨论页，采集前必须由你确认。</CardDescription>
                </div>
                <Button size="sm" variant="outline" onClick={refreshNowcoder} disabled={statusBusy}><RefreshCw className={`h-3.5 w-3.5 ${statusBusy ? 'animate-spin' : ''}`} /> 检查状态</Button>
              </div>
            </CardHeader>
            <CardContent className="pt-4">
              {!nowcoder ? (
                <div className="rounded-xl border border-dashed border-border bg-muted/30 px-4 py-5">
                  <div className="flex items-center gap-2 text-sm font-medium"><Search className="h-4 w-4 text-muted-foreground" /> 检查专用浏览器是否就绪</div>
                  <p className="mt-1 text-xs text-muted-foreground">状态检查不会采集内容，也不会读取 Cookie 或登录凭据。</p>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-xl border border-border bg-muted/35 p-4">
                      <div className="flex items-center gap-2 text-sm font-medium"><GitBranch className="h-4 w-4 text-primary" /> 浏览器运行时</div>
                      <div className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
                        <span className={`h-2 w-2 rounded-full ${nowcoder.runtime?.running ? 'bg-emerald-500' : 'bg-slate-400'}`} />
                        {nowcoder.runtime?.running ? '已连接' : '未启动'}
                        {nowcoder.runtime?.chrome_port && <span>· CDP {nowcoder.runtime.chrome_port}</span>}
                      </div>
                    </div>
                    <div className="rounded-xl border border-border bg-muted/35 p-4">
                      <div className="flex items-center gap-2 text-sm font-medium"><CheckCircle2 className="h-4 w-4 text-primary" /> 牛客登录</div>
                      <div className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
                        <span className={`h-2 w-2 rounded-full ${nowcoder.login?.logged_in ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                        {nowcoder.login?.logged_in ? '已登录' : '尚未登录'}
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Button size="sm" variant="outline" onClick={openLogin} disabled={statusBusy}>打开登录页</Button>
                    <span className="text-xs text-muted-foreground">登录在你自己的浏览器窗口中完成，页面不会记录凭据。</span>
                  </div>
                  {nowcoder.error && <p className="text-xs text-destructive">{nowcoder.error}</p>}
                </div>
              )}
              {!nowcoder?.runtime?.running && (
                <details className="mt-4 text-xs text-muted-foreground">
                  <summary className="cursor-pointer font-medium text-foreground">如何启动专用浏览器？</summary>
                  <p className="mt-2 rounded-lg bg-muted/40 p-3 font-mono text-[11px]">.\scripts\windows\start_nowcoder_browser.ps1</p>
                </details>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><BookOpen className="h-4 w-4 text-primary" /> 训练来源工作方式</CardTitle>
              <CardDescription>每种来源都进入同一个任务工作流，最终汇成可追溯的题目集合。</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-3">
              {[
                { icon: Search, title: '智能搜索', text: '按公司和岗位筛选牛客候选，勾选后再采集。' },
                { icon: Globe2, title: '手动采集', text: '粘贴你确认过的公开 /discuss/ 讨论页 URL。' },
                { icon: FileText, title: '本地导入', text: '粘贴自有面经文本，提取显式问题并按内容去重。' },
              ].map(({ icon: Icon, title, text }) => (
                <div key={title} className="rounded-xl border border-border bg-muted/20 p-4">
                  <Icon className="h-5 w-5 text-primary" />
                  <div className="mt-3 text-sm font-semibold">{title}</div>
                  <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{text}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </section>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-3"><CardTitle className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-primary" /> 下一步建议</CardTitle></CardHeader>
            <CardContent className="space-y-3 pt-0">
              {resumable.slice(0, 3).map((task) => (
                <Link key={task.id} to={`/tasks/${task.id}`} className="group flex items-center gap-3 rounded-xl border border-border p-3 transition-colors hover:border-primary/30 hover:bg-secondary/40">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-secondary text-primary"><Target className="h-4 w-4" /></div>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">{task.target_role}</div>
                    <div className="mt-0.5 text-xs text-muted-foreground">{STAGE_COPY[task.status] ?? STATUS_LABELS[task.status] ?? task.status}</div>
                  </div>
                  <ChevronRight className="h-4 w-4 text-muted-foreground group-hover:text-primary" />
                </Link>
              ))}
              {resumable.length === 0 && <p className="rounded-xl bg-muted/35 p-4 text-sm leading-relaxed text-muted-foreground">没有待续任务。新建一个岗位训练后，这里会提示导入来源或确认题单。</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3"><CardTitle className="flex items-center gap-2"><Target className="h-4 w-4 text-primary" /> 可复盘成果</CardTitle></CardHeader>
            <CardContent className="space-y-2 pt-0">
              {reportable.length ? reportable.slice(0, 4).map((task) => (
                <Link key={task.id} to={`/tasks/${task.id}/report`} className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 text-sm hover:bg-secondary/50">
                  <span className="truncate">{task.target_role}</span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                </Link>
              )) : <p className="text-sm leading-relaxed text-muted-foreground">完成一轮问答后会生成能力画像与七天练习计划。</p>}
            </CardContent>
          </Card>

          <div className="rounded-2xl border border-primary/15 bg-primary/[0.06] p-4">
            <div className="flex items-center gap-2 text-sm font-semibold"><FileSearch className="h-4 w-4 text-primary" /> 本地知识，不乱用</div>
            <p className="mt-2 text-xs leading-relaxed text-muted-foreground">面经与回答默认只保存在 SQLite。云端 AI 只接收当前任务需要的最小上下文。</p>
          </div>
        </aside>
      </div>

      <section>
        <div className="mb-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-lg font-semibold">全部训练任务</h2>
            <p className="mt-1 text-sm text-muted-foreground">按状态和关键词筛选，进入来源、题单、面试或报告。</p>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="flex rounded-xl border border-border bg-card p-1">
              {[{ key: 'all', label: '全部' }, { key: 'active', label: '进行中' }, { key: 'ready', label: '可继续' }].map((item) => (
                <button key={item.key} onClick={() => setFilter(item.key as typeof filter)} className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${filter === item.key ? 'bg-secondary text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'}`}>{item.label}</button>
              ))}
            </div>
            <div className="relative min-w-52">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
              <Input className="pl-9" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="搜索岗位或公司" />
            </div>
          </div>
        </div>
        <div className="space-y-2">
          {filtered.map((task) => (
            <Link key={task.id} to={`/tasks/${task.id}`}>
              <Card className="transition-all hover:border-primary/25 hover:shadow-[0_9px_28px_rgba(21,35,48,0.06)]">
                <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
                  <div className="flex min-w-0 flex-1 items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-secondary text-primary"><Target className="h-4 w-4" /></div>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2"><span className="truncate font-semibold">{task.target_role}</span><Badge variant="muted">{STATUS_LABELS[task.status] ?? task.status}</Badge></div>
                      <div className="mt-1 text-xs text-muted-foreground">{[task.company, task.city].filter(Boolean).join(' · ') || '未填写公司'} · 更新于 {formatTime(task.updated_at)}</div>
                    </div>
                  </div>
                  <div className="grid w-full grid-cols-3 gap-3 text-center sm:w-[300px]">
                    <div><div className="text-sm font-semibold">{task.counts?.sources ?? 0}</div><div className="text-[10px] text-muted-foreground">来源</div></div>
                    <div><div className="text-sm font-semibold">{task.counts?.questions ?? 0}</div><div className="text-[10px] text-muted-foreground">题目</div></div>
                    <div><div className="text-sm font-semibold">{taskProgress(task)}%</div><div className="text-[10px] text-muted-foreground">进度</div></div>
                  </div>
                  <ChevronRight className="hidden h-4 w-4 text-muted-foreground sm:block" />
                </CardContent>
              </Card>
            </Link>
          ))}
          {filtered.length === 0 && <Card className="border-dashed"><CardContent className="py-10 text-center text-sm text-muted-foreground">没有符合当前条件的任务。</CardContent></Card>}
        </div>
      </section>
    </div>
  )
}

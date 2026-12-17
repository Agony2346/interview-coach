import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, FileUp, Globe, Play, ShieldCheck, Sparkles, Wand2 } from 'lucide-react'
import { api, ApiError } from '@/lib/api'
import type {
  Evaluation,
  NowcoderStatus,
  Question,
  Source,
  SuggestResult,
  Task,
  TaskCounts,
} from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { useOperations } from '@/hooks/useOperations'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input, Textarea } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Spinner } from '@/components/ui/spinner'
import { OpBanner } from '@/components/task/OpBanner'
import { ConfirmBar } from '@/components/task/ConfirmBar'
import { SourceList } from '@/components/task/SourceList'
import { BlueprintReview } from '@/components/task/BlueprintReview'
import { AnswerBox } from '@/components/task/AnswerBox'
import { EvalPanel } from '@/components/task/EvalPanel'
import { STATUS_LABELS, cn, formatTime } from '@/lib/utils'

const STAGES = ['来源', '题单', '面试', '报告'] as const

function stageOf(status: string): number {
  if (['draft', 'sourcing', 'sources_ready'].includes(status)) return 0
  if (status === 'blueprint_ready') return 1
  if (status === 'interviewing' || status === 'paused') return 2
  return 3
}

export default function TaskDetailPage() {
  const { taskId = '' } = useParams()
  const fetchTask = useCallback(() => api.task(taskId), [taskId])
  const { data, refresh } = usePoll(fetchTask, 3000)

  const [sources, setSources] = useState<Source[]>([])
  const [questions, setQuestions] = useState<Question[]>([])
  const [current, setCurrent] = useState<Question | null>(null)
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null)
  const [text, setText] = useState('')
  const [nowcoder, setNowcoder] = useState<NowcoderStatus | null>(null)
  const [collectUrls, setCollectUrls] = useState('')
  const [message, setMessage] = useState('')
  const [suggest, setSuggest] = useState<SuggestResult | null>(null)
  const [selected, setSelected] = useState<Set<string>>(new Set())

  const refreshAux = useCallback(async () => {
    try {
      const [src, bp, q] = await Promise.all([
        api.sources(taskId),
        api.blueprint(taskId),
        api.question(taskId),
      ])
      setSources(src.sources)
      setQuestions(bp.questions)
      setCurrent(q.question)
    } catch {
      /* task may not exist yet */
    }
  }, [taskId])

  const { ops, refresh: refreshOps } = useOperations((settled) => {
    refresh()
    refreshAux()
    const result = settled.last?.result as
      | { evaluation?: Evaluation; candidates?: SuggestResult['candidates']; queries?: string[]; query_errors?: SuggestResult['query_errors']; used_ai?: boolean }
      | null
    if (settled.last?.kind === 'answer' && settled.last.status === 'succeeded' && result?.evaluation) {
      setEvaluation(result.evaluation)
    }
    if (settled.last?.kind === 'suggest' && settled.last.status === 'succeeded' && result?.candidates) {
      // Snapshot into state: the op runner only keeps the latest snapshot.
      const value: SuggestResult = {
        candidates: result.candidates,
        queries: result.queries ?? [],
        query_errors: result.query_errors ?? [],
        used_ai: Boolean(result.used_ai),
      }
      setSuggest(value)
      setSelected(new Set(value.candidates.map((candidate) => candidate.url)))
    }
  })

  useEffect(() => {
    refreshAux()
  }, [refreshAux])

  useEffect(() => {
    api.nowcoderStatus().then(setNowcoder).catch(() => setNowcoder(null))
  }, [])

  const task: Task | undefined = data?.task
  const counts: TaskCounts | undefined = data?.counts
  const stage = task ? stageOf(task.status) : 0
  const running = ops.current !== null

  const runOp = async (fn: () => Promise<unknown>) => {
    setMessage('')
    try {
      await fn()
    } catch (err) {
      setMessage(err instanceof ApiError ? `${err.message}${err.errorType === 'login_required' ? '（请先在专用浏览器登录牛客）' : ''}` : String(err))
    }
    refreshOps()
    refreshAux()
    refresh()
  }

  if (!task) {
    return (
      <div className="flex justify-center py-16">
        <Spinner className="h-6 w-6" />
      </div>
    )
  }

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> 返回工作总览
        </Link>
        {stage === 3 && (
          <Link to={`/tasks/${taskId}/report`} className="inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline">
            查看完整报告 <ArrowRight className="h-4 w-4" />
          </Link>
        )}
      </div>

      <section className="relative mb-5 overflow-hidden rounded-[1.4rem] border border-border bg-card p-5 shadow-[0_12px_38px_rgba(21,35,48,0.05)] sm:p-7">
        <div className="absolute right-0 top-0 h-40 w-40 translate-x-12 -translate-y-12 rounded-full bg-teal-400/10 blur-3xl" />
        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <Badge>{STATUS_LABELS[task.status] ?? task.status}</Badge>
              {task.company && <Badge variant="muted">{task.company}</Badge>}
              {task.city && <Badge variant="muted">{task.city}</Badge>}
            </div>
            <h1 className="truncate text-2xl font-semibold tracking-tight sm:text-3xl">{task.target_role}</h1>
            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
              <span>难度 {task.difficulty === 'easy' ? '简单' : task.difficulty === 'hard' ? '困难' : '中等'}</span>
              {task.level && <span>{task.level}</span>}
              {task.interview_type && <span>{task.interview_type}</span>}
              <span>更新于 {formatTime(task.updated_at)}</span>
            </div>
          </div>
          {counts && (
            <div className="grid grid-cols-3 gap-2 sm:min-w-[300px]">
              <div className="rounded-xl bg-secondary/65 px-3 py-2.5 text-center">
                <div className="text-lg font-semibold">{counts.sources}</div><div className="text-[10px] text-muted-foreground">面经来源</div>
              </div>
              <div className="rounded-xl bg-secondary/65 px-3 py-2.5 text-center">
                <div className="text-lg font-semibold">{counts.questions}</div><div className="text-[10px] text-muted-foreground">题单题目</div>
              </div>
              <div className="rounded-xl bg-secondary/65 px-3 py-2.5 text-center">
                <div className="text-lg font-semibold">{counts.resolved}/{counts.questions}</div><div className="text-[10px] text-muted-foreground">已处理</div>
              </div>
            </div>
          )}
        </div>
      </section>

      <div className="mb-6 overflow-hidden rounded-2xl border border-border bg-card/70 p-2">
        <div className="grid grid-cols-4 gap-1.5">
          {STAGES.map((label, index) => {
            const complete = index < stage
            const current = index === stage
            return (
              <div key={label} className={cn('relative flex items-center gap-2 rounded-xl px-3 py-2.5 transition-colors', current ? 'bg-primary text-primary-foreground' : complete ? 'bg-secondary text-secondary-foreground' : 'text-muted-foreground')}>
                <span className={cn('flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-semibold', current ? 'bg-white/15 text-white' : complete ? 'bg-primary/10 text-primary' : 'bg-muted')}>
                  {complete ? <Check className="h-3.5 w-3.5" /> : index + 1}
                </span>
                <span className="truncate text-xs font-semibold sm:text-sm">{label}</span>
                {index < STAGES.length - 1 && <ArrowRight className="ml-auto hidden h-3.5 w-3.5 opacity-35 sm:block" />}
              </div>
            )
          })}
        </div>
      </div>

      <OpBanner ops={ops} />
      {message && <div className="mb-4 rounded-xl border border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive">{message}</div>}

      {/* Stage 1: sources */}
      {stage === 0 && (
        <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(320px,0.85fr)]">
          <div className="space-y-4">
          <Card className="overflow-hidden border-primary/15">
            <CardHeader className="border-b border-border/60 bg-gradient-to-r from-secondary/70 to-card">
              <CardTitle className="flex items-center gap-2 text-base">
                <Wand2 className="h-4 w-4 text-primary" /> 智能搜集面经（推荐）
              </CardTitle>
              <CardDescription>
                按公司 + 岗位自动搜索牛客面经并排序推荐；勾选后一键采集并生成题单。
                {suggest?.used_ai ? ' 查询词由 AI 结合 JD 生成。' : ''}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {!suggest && (
                <ConfirmBar
                  description="搜索是只读操作，不会写入任何数据。"
                  confirmLabel="开始智能搜集"
                  busy={running}
                  onConfirm={() => runOp(() => api.opSuggest(taskId))}
                />
              )}
              {suggest && (
                <>
                  <div className="flex flex-wrap gap-1.5 text-xs text-muted-foreground">
                    查询词：
                    {suggest.queries.map((query) => (
                      <Badge key={query} variant="muted">{query}</Badge>
                    ))}
                    {suggest.query_errors.map((item) => (
                      <Badge key={item.query} variant="warning">{item.query} 搜索失败</Badge>
                    ))}
                  </div>
                  {suggest.candidates.length === 0 ? (
                    <p className="py-4 text-center text-sm text-muted-foreground">
                      没有搜到相关面经，可以手动粘贴面经文本或直接生成题单。
                    </p>
                  ) : (
                    <div className="space-y-1.5">
                      {suggest.candidates.map((candidate) => (
                        <label
                          key={candidate.url}
                          className="flex cursor-pointer items-center gap-2 rounded-md border border-border p-2 text-sm hover:bg-accent"
                        >
                          <input
                            type="checkbox"
                            checked={selected.has(candidate.url)}
                            onChange={(event) => {
                              const next = new Set(selected)
                              if (event.target.checked) next.add(candidate.url)
                              else next.delete(candidate.url)
                              setSelected(next)
                            }}
                          />
                          <span className="flex-1">{candidate.title}</span>
                          <Badge variant="muted">相关度 {candidate.score}</Badge>
                        </label>
                      ))}
                    </div>
                  )}
                  <ConfirmBar
                    description={`采集勾选的 ${selected.size} 篇面经并生成面试题单（采集入库授权）。`}
                    confirmLabel="采集选中并生成题单"
                    busy={running}
                    disabled={selected.size === 0}
                    onConfirm={() => runOp(() => api.opSmartPrepare(taskId, [...selected]))}
                  />
                </>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileUp className="h-4 w-4" /> 导入面经文本
              </CardTitle>
              <CardDescription>粘贴面经文本（支持一次多段）；也可以从牛客公开讨论页采集。</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Textarea
                value={text}
                onChange={(event) => setText(event.target.value)}
                rows={6}
                placeholder={'例：\nQ1. 如何处理缓存穿透？\nQ2. 如何设计订单号服务？'}
              />
              <ConfirmBar
                description="导入的文本会保存到本地库并提取显式问题。"
                confirmLabel="导入并提取"
                busy={running}
                disabled={!text.trim()}
                onConfirm={() =>
                  runOp(async () => {
                    await api.opImport(taskId, [{ text, title: '用户导入面经' }])
                    setText('')
                  })
                }
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Globe className="h-4 w-4" /> 牛客公开讨论采集
              </CardTitle>
              <CardDescription>
                {nowcoder?.runtime.running
                  ? nowcoder.login?.logged_in
                    ? '浏览器会话就绪，已登录牛客。'
                    : '浏览器会话就绪，但尚未登录——请先在专用 Chrome 窗口登录。'
                  : '浏览器运行时未启动：先运行 scripts/windows/start_nowcoder_browser.ps1'}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input
                value={collectUrls}
                onChange={(event) => setCollectUrls(event.target.value)}
                placeholder="粘贴讨论页 URL，每行一个（仅限 nowcoder.com/discuss/）"
              />
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => api.nowcoderLogin().catch((err) => setMessage(String(err)))}>
                  打开登录页
                </Button>
                <Button variant="outline" onClick={() => api.nowcoderStatus().then(setNowcoder)}>
                  刷新登录状态
                </Button>
              </div>
              <ConfirmBar
                description="采集只读公开讨论页，内容入库前请确认这些 URL 是你挑选的。"
                confirmLabel="确认采集"
                busy={running}
                disabled={!collectUrls.trim()}
                onConfirm={() =>
                  runOp(() =>
                    api.opCollect(taskId, {
                      urls: collectUrls.split('\n').map((line) => line.trim()).filter(Boolean),
                    }),
                  )
                }
              />
            </CardContent>
          </Card>

          <SourceList sources={sources} />

          </div>
          <aside className="space-y-4 xl:sticky xl:top-6">
            <Card>
              <CardHeader className="pb-3"><CardTitle className="text-sm">来源准备进度</CardTitle></CardHeader>
              <CardContent className="space-y-3 pt-0">
                <div className="flex items-center justify-between text-sm"><span className="text-muted-foreground">已导入来源</span><strong>{sources.length}</strong></div>
                <div className="flex items-center justify-between text-sm"><span className="text-muted-foreground">来源能力</span><span className="text-xs">搜索 / 采集 / 本地</span></div>
                <p className="rounded-xl bg-muted/40 p-3 text-xs leading-relaxed text-muted-foreground">来源越贴近目标岗位，题单质量和证据覆盖越好。所有来源都可以在题目中追溯到原始记录。</p>
              </CardContent>
            </Card>
            <ConfirmBar
              description="来源已就绪？下一步将生成题单（AI 出题）。"
              confirmLabel="生成题单"
              busy={running}
              disabled={sources.length === 0}
              onConfirm={() => runOp(() => api.opPrepare(taskId))}
            />
          </aside>
        </div>
      )}

      {/* Stage 2: blueprint review */}
      {stage === 1 && (
        <div className="mx-auto max-w-5xl space-y-5">
          <div className="rounded-2xl border border-amber-500/20 bg-amber-500/[0.07] p-5">
            <div className="flex items-center gap-2 font-semibold text-amber-900 dark:text-amber-100"><ShieldCheck className="h-4 w-4" /> 题单审查是开始面试前的必要步骤</div>
            <p className="mt-2 text-sm leading-relaxed text-amber-900/70 dark:text-amber-100/70">确认后才开始面试。你可以先检查题目主题、难度、观察信号和来源覆盖，再决定是否重新生成。</p>
          </div>
          <BlueprintReview questions={questions} />
          <div className="flex justify-end">
            <Button variant="outline" disabled={running} onClick={() => runOp(() => api.opPrepare(taskId))}>
              对题单不满意？重新生成
            </Button>
          </div>
          <ConfirmBar
            description="确认题单并开始面试？开始后将一次展示一道题。"
            confirmLabel="确认题单，开始面试"
            busy={running}
            onConfirm={() =>
              runOp(async () => {
                await api.approve(taskId)
              })
            }
          />
        </div>
      )}

      {/* Stage 3: interview */}
      {stage === 2 && (
        <div className="space-y-4">
          {current ? (
            <>
              <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_280px]">
                <Card className="overflow-hidden border-primary/20 shadow-[0_16px_48px_rgba(21,35,48,0.08)]">
                  <div className="h-1 bg-gradient-to-r from-teal-400 via-cyan-500 to-sky-500" />
                  <CardHeader className="border-b border-border/60 bg-gradient-to-br from-secondary/45 to-card pb-5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge>第 {current.ordinal} 题</Badge>
                      <Badge variant="muted">{current.topic}</Badge>
                      <Badge variant={current.difficulty === 'hard' ? 'destructive' : current.difficulty === 'easy' ? 'success' : 'warning'}>
                        {current.difficulty === 'hard' ? '困难' : current.difficulty === 'easy' ? '简单' : '中等'}
                      </Badge>
                    </div>
                    <CardTitle className="mt-3 text-balance text-xl font-medium leading-8">{current.prompt}</CardTitle>
                  </CardHeader>
                  <CardContent className="pt-5">
                    <AnswerBox
                      busy={running}
                      onSubmit={(answer) =>
                        runOp(async () => {
                          await api.opAnswer(taskId, answer)
                          setEvaluation(null)
                          refreshOps()
                        })
                      }
                      onSkip={() => runOp(() => api.skip(taskId))}
                    />
                  </CardContent>
                </Card>
                <aside className="space-y-4">
                  <div className="rounded-2xl border border-border bg-card p-4 shadow-sm">
                    <div className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">本题观察重点</div>
                    {current.expected_signals.length > 0 ? (
                      <div className="mt-3 space-y-2">
                        {current.expected_signals.map((signal, index) => (
                          <div key={index} className="flex items-start gap-2 text-xs leading-relaxed"><span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" /> {signal}</div>
                        ))}
                      </div>
                    ) : <p className="mt-3 text-xs text-muted-foreground">暂无额外观察信号。</p>}
                  </div>
                  <div className="rounded-2xl border border-primary/15 bg-primary/[0.06] p-4">
                    <div className="flex items-center gap-2 text-sm font-semibold"><Sparkles className="h-4 w-4 text-primary" /> 答题建议</div>
                    <p className="mt-2 text-xs leading-relaxed text-muted-foreground">先给结论，再展开方案与取舍，最后用项目数据或结果闭环。证据不足时，评分会明确标出。</p>
                  </div>
                </aside>
              </div>
              {evaluation && <EvalPanel evaluation={evaluation} />}
            </>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle>所有题目已作答或跳过</CardTitle>
                <CardDescription>可以生成最终报告了。</CardDescription>
              </CardHeader>
              <CardContent>
                <ConfirmBar
                  description="生成最终报告（AI 汇总评分与七天计划）。"
                  confirmLabel="生成报告"
                  busy={running}
                  onConfirm={() => runOp(() => api.opFinish(taskId, true))}
                />
              </CardContent>
            </Card>
          )}
          <details className="text-sm text-muted-foreground">
            <summary className="cursor-pointer">题单回顾（{questions.length} 题）</summary>
            <div className="mt-2">
              <BlueprintReview questions={questions} />
            </div>
          </details>
        </div>
      )}

      {/* Stage 4: report */}
      {stage === 3 && (
        <Card>
          <CardHeader>
            <CardTitle>报告已就绪</CardTitle>
            <CardDescription>查看五维能力画像、逐题回顾和七天练习计划。</CardDescription>
          </CardHeader>
          <CardContent>
            <Link to={`/tasks/${taskId}/report`}>
              <Button>
                <Play className="h-4 w-4" /> 打开报告
              </Button>
            </Link>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

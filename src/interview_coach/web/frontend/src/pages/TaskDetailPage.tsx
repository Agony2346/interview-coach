import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, FileUp, Globe, Play, Sparkles, Wand2 } from 'lucide-react'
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
import { STATUS_LABELS, cn } from '@/lib/utils'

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
      <Link to="/" className="mb-4 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> 返回任务列表
      </Link>
      <div className="mb-6 flex items-center gap-3">
        <h1 className="text-2xl font-semibold">{task.target_role}</h1>
        {task.company && <Badge variant="muted">{task.company}</Badge>}
        <Badge>{STATUS_LABELS[task.status] ?? task.status}</Badge>
        {counts && (
          <span className="ml-auto text-sm text-muted-foreground">
            来源 {counts.sources} · 题目 {counts.questions} · 已处理 {counts.resolved}/{counts.questions}
          </span>
        )}
      </div>

      <div className="mb-6 flex items-center gap-2">
        {STAGES.map((label, index) => (
          <div key={label} className="flex items-center gap-2">
            <span
              className={cn(
                'flex h-7 w-7 items-center justify-center rounded-full text-xs font-medium',
                index === stage ? 'bg-primary text-primary-foreground' : index < stage ? 'bg-primary/20 text-primary' : 'bg-muted text-muted-foreground',
              )}
            >
              {index + 1}
            </span>
            <span className={cn('text-sm', index === stage ? 'font-medium' : 'text-muted-foreground')}>{label}</span>
            {index < STAGES.length - 1 && <span className="h-px w-10 bg-border" />}
          </div>
        ))}
      </div>

      <OpBanner ops={ops} />
      {message && <p className="mb-4 text-sm text-destructive">{message}</p>}

      {/* Stage 1: sources */}
      {stage === 0 && (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Wand2 className="h-4 w-4" /> 智能搜集面经（推荐）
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

          <ConfirmBar
            description="来源已就绪？下一步将生成题单（AI 出题）。"
            confirmLabel="生成题单"
            busy={running}
            disabled={sources.length === 0}
            onConfirm={() => runOp(() => api.opPrepare(taskId))}
          />
        </div>
      )}

      {/* Stage 2: blueprint review */}
      {stage === 1 && (
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">请审查题单。确认后才会开始面试——这是不可跳过的人工闸门。</p>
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
              <Card>
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <Badge variant="muted">第 {current.ordinal} 题</Badge>
                    <Badge>{current.topic}</Badge>
                    <Badge variant={current.difficulty === 'hard' ? 'destructive' : current.difficulty === 'easy' ? 'success' : 'warning'}>
                      {current.difficulty}
                    </Badge>
                  </div>
                  <CardTitle className="mt-2 text-base font-normal leading-relaxed">{current.prompt}</CardTitle>
                  {current.expected_signals.length > 0 && (
                    <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                      <Sparkles className="h-3 w-3" /> 观察信号：
                      {current.expected_signals.map((signal, index) => (
                        <Badge key={index} variant="muted">{signal}</Badge>
                      ))}
                    </div>
                  )}
                </CardHeader>
                <CardContent>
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

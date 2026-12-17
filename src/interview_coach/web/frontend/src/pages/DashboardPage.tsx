import { useCallback, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Bot,
  BriefcaseBusiness,
  CheckCircle2,
  ChevronRight,
  CircleDot,
  Clock3,
  Database,
  FileText,
  Link2,
  Plus,
  Sparkles,
  Target,
  Trophy,
  Wand2,
} from 'lucide-react'
import { api } from '@/lib/api'
import type { AiConfigView, JobPosting, Task } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { useOperations } from '@/hooks/useOperations'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Dialog } from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Spinner } from '@/components/ui/spinner'
import { TaskCard } from '@/components/task/TaskCard'
import { OpBanner } from '@/components/task/OpBanner'
import { ConfirmBar } from '@/components/task/ConfirmBar'

function MetricCard({
  label,
  value,
  note,
  icon: Icon,
  accent,
}: {
  label: string
  value: string | number
  note: string
  icon: typeof Target
  accent: string
}) {
  return (
    <Card className="overflow-hidden">
      <CardContent className="relative p-5">
        <div className={`absolute inset-x-0 top-0 h-1 ${accent}`} />
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">{label}</div>
            <div className="mt-3 text-3xl font-semibold tracking-tight">{value}</div>
            <div className="mt-1 text-xs text-muted-foreground">{note}</div>
          </div>
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-muted text-foreground/70">
            <Icon className="h-5 w-5" />
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

export default function DashboardPage() {
  const fetchState = useCallback(() => api.state(), [])
  const fetchConfig = useCallback(() => api.aiConfig(), [])
  const { data, error, refresh } = usePoll(fetchState, 5000)
  const { data: configData } = usePoll(fetchConfig, 30_000)
  const { ops } = useOperations(() => refresh())
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState({ target_role: '', company: '', jd: '', difficulty: 'medium', question_count: 8 })
  const [previewErrors, setPreviewErrors] = useState<string[]>([])
  const [creating, setCreating] = useState(false)
  const [jobUrl, setJobUrl] = useState('')
  const [parsing, setParsing] = useState(false)
  const [posting, setPosting] = useState<JobPosting | null>(null)

  const composeJd = (p: JobPosting) => {
    const meta = [p.company, p.city, p.salary, p.experience, p.education].filter(Boolean).join('｜')
    return `【职位】${p.title}\n【公司】${meta}\n\n${p.jd}`
  }

  const parseJob = async () => {
    setParsing(true)
    setPreviewErrors([])
    try {
      const { posting: parsed } = await api.jobParse(jobUrl.trim())
      setPosting(parsed)
      setForm((current) => ({
        ...current,
        target_role: parsed.title || current.target_role,
        company: parsed.company || current.company,
        jd: composeJd(parsed),
      }))
    } catch (err) {
      setPosting(null)
      setPreviewErrors([err instanceof Error ? err.message : String(err)])
    } finally {
      setParsing(false)
    }
  }

  const create = async () => {
    setCreating(true)
    setPreviewErrors([])
    try {
      const preview = await api.previewTask(form)
      if (!preview.ok) {
        setPreviewErrors(preview.errors)
        return
      }
      await api.createTask(form)
      setOpen(false)
      setForm({ target_role: '', company: '', jd: '', difficulty: 'medium', question_count: 8 })
      setJobUrl('')
      setPosting(null)
      refresh()
    } catch (err) {
      setPreviewErrors([err instanceof Error ? err.message : String(err)])
    } finally {
      setCreating(false)
    }
  }

  const tasks: Task[] = data?.tasks ?? []
  const config: AiConfigView | undefined = configData?.config
  const activeTasks = tasks.filter((task) => !['completed', 'cancelled', 'aborted'].includes(task.status))
  const completedTasks = tasks.filter((task) => task.status === 'completed' || task.status === 'report_ready')
  const interviewTasks = tasks.filter((task) => task.status === 'interviewing' || task.status === 'paused')
  const sourceCount = tasks.reduce((sum, task) => sum + (task.counts?.sources ?? 0), 0)
  const questionCount = tasks.reduce((sum, task) => sum + (task.counts?.questions ?? 0), 0)
  const resolvedCount = tasks.reduce((sum, task) => sum + (task.counts?.resolved ?? 0), 0)
  const progress = questionCount > 0 ? Math.round((resolvedCount / questionCount) * 100) : 0
  const heroTask = interviewTasks[0] ?? activeTasks[0]
  const recent = useMemo(
    () => [...tasks].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()).slice(0, 5),
    [tasks],
  )

  const quickActions = [
    {
      to: `/?create=1`,
      onClick: () => setOpen(true),
      icon: BriefcaseBusiness,
      title: '新建训练任务',
      text: '粘贴岗位链接，或直接填写 JD 开始。',
      tone: 'bg-teal-50 text-teal-800 dark:bg-teal-950/40 dark:text-teal-200',
    },
    {
      to: '/library',
      icon: BookOpen,
      title: '管理面经来源',
      text: '搜索牛客面经、导入文本、查看题库资产。',
      tone: 'bg-amber-50 text-amber-800 dark:bg-amber-950/35 dark:text-amber-200',
    },
    {
      to: heroTask ? `/tasks/${heroTask.id}` : '/library',
      icon: PlayIcon,
      title: heroTask ? '继续当前训练' : '体验模拟面试',
      text: heroTask ? `${heroTask.target_role} · 从上次中断处继续。` : '先从任务页准备来源与题单。',
      tone: 'bg-sky-50 text-sky-800 dark:bg-sky-950/35 dark:text-sky-200',
    },
    {
      to: '/settings',
      icon: Database,
      title: '配置与数据',
      text: '切换 AI 模型，备份、导出或管理任务。',
      tone: 'bg-rose-50 text-rose-800 dark:bg-rose-950/30 dark:text-rose-200',
    },
  ]

  return (
    <div className="space-y-7">
      <section className="relative overflow-hidden rounded-[1.5rem] border border-[#17324b]/10 bg-[#10243a] px-6 py-7 text-white shadow-[0_18px_50px_rgba(16,36,58,0.18)] sm:px-8 sm:py-9">
        <div className="absolute -right-20 -top-28 h-80 w-80 rounded-full border-[52px] border-teal-300/10" />
        <div className="absolute bottom-[-6rem] right-[22%] h-52 w-52 rounded-full bg-amber-300/10 blur-3xl" />
        <div className="relative grid gap-8 xl:grid-cols-[1.45fr_0.85fr] xl:items-center">
          <div>
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <Badge className="border-white/15 bg-white/10 text-teal-100">InterviewCoach Workspace</Badge>
              <span className="flex items-center gap-1.5 text-xs text-slate-400">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-300 shadow-[0_0_0_4px_rgba(110,231,183,0.12)]" />
                本地数据已连接
              </span>
            </div>
            <h1 className="text-balance text-3xl font-semibold leading-tight tracking-tight sm:text-[2.35rem] 2xl:text-[2.7rem]">
              把每一次练习，变成下一次面试的底气。
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-300 sm:text-[15px]">
              从岗位 JD 和真实面经出发，完成题单确认、逐题作答、五维评分和七天复盘。你掌控每个关键决定，AI 负责节省准备时间。
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Button className="bg-teal-300 text-[#10243a] hover:bg-teal-200" onClick={() => setOpen(true)}>
                <Plus className="h-4 w-4" /> 开始新的训练
              </Button>
              {heroTask ? (
                <Link to={`/tasks/${heroTask.id}`}>
                  <Button variant="outline" className="border-white/20 bg-white/5 text-white hover:bg-white/10">
                    继续 {heroTask.target_role} <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
              ) : (
                <Link to="/library">
                  <Button variant="outline" className="border-white/20 bg-white/5 text-white hover:bg-white/10">
                    查看能力中心 <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-white/10 bg-white/[0.06] p-5 backdrop-blur-sm">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-medium"><CircleDot className="h-4 w-4 text-teal-300" /> 当前训练节奏</div>
              <span className="text-xs text-slate-400">{progress}% 已完成</span>
            </div>
            <div className="mt-5 flex items-end gap-2">
              <span className="text-4xl font-semibold">{resolvedCount}</span>
              <span className="pb-1 text-sm text-slate-400">/ {questionCount} 题已处理</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/10">
              <div className="h-full rounded-full bg-gradient-to-r from-teal-300 to-cyan-400 transition-all" style={{ width: `${progress}%` }} />
            </div>
            <div className="mt-5 grid grid-cols-2 gap-3 border-t border-white/10 pt-4">
              <div>
                <div className="text-xs text-slate-400">进行中的任务</div>
                <div className="mt-1 text-lg font-semibold">{activeTasks.length}</div>
              </div>
              <div>
                <div className="text-xs text-slate-400">当前 AI 模式</div>
                <div className="mt-1 truncate text-sm font-medium text-teal-100">{config?.mode === 'openai-compatible' ? config.model || '已连接' : '离线模式'}</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <OpBanner ops={ops} />
      {error && <p className="rounded-xl border border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive">{error}</p>}

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="训练任务" value={tasks.length} note={`${activeTasks.length} 个仍在进行`} icon={Target} accent="bg-teal-500" />
        <MetricCard label="面经来源" value={sourceCount} note="已进入本地知识库" icon={FileText} accent="bg-amber-500" />
        <MetricCard label="生成题目" value={questionCount} note={`${resolvedCount} 题已作答或跳过`} icon={Sparkles} accent="bg-sky-500" />
        <MetricCard label="完成复盘" value={completedTasks.length} note="包含报告已准备好的任务" icon={Trophy} accent="bg-rose-500" />
      </section>

      <section>
        <div className="mb-3 flex items-end justify-between">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">快速开始</h2>
            <p className="mt-1 text-sm text-muted-foreground">所有核心能力从这里进入。</p>
          </div>
        </div>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {quickActions.map(({ to, onClick, icon: Icon, title, text, tone }) => {
            const content = (
              <Card className="group h-full cursor-pointer transition-all hover:-translate-y-0.5 hover:border-primary/25 hover:shadow-[0_14px_36px_rgba(21,35,48,0.08)]">
                <CardContent className="flex h-full gap-4 p-5">
                  <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${tone}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <div className="font-semibold">{title}</div>
                      <ArrowRight className="h-4 w-4 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-primary" />
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{text}</p>
                  </div>
                </CardContent>
              </Card>
            )
            return onClick ? (
              <button key={title} className="h-full text-left" onClick={onClick}>{content}</button>
            ) : (
              <Link key={title} to={to} className="h-full">{content}</Link>
            )
          })}
        </div>
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(300px,0.65fr)]">
        <section>
          <div className="mb-3 flex items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold tracking-tight">最近训练</h2>
              <p className="mt-1 text-sm text-muted-foreground">按最近更新时间排序，继续完成或打开复盘。</p>
            </div>
            <Button size="sm" onClick={() => setOpen(true)}><Plus className="h-3.5 w-3.5" /> 新建</Button>
          </div>
          {!data && !error && <div className="flex justify-center py-16"><Spinner className="h-6 w-6" /></div>}
          {tasks.length === 0 && data && (
            <Card className="border-dashed bg-card/60">
              <CardHeader className="items-center py-12 text-center">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-secondary text-primary"><BriefcaseBusiness className="h-6 w-6" /></div>
                <CardTitle className="mt-2 text-lg">从第一个目标岗位开始</CardTitle>
                <CardDescription className="max-w-md">粘贴招聘链接或手动填写 JD，然后导入面经、确认题单并开始模拟面试。</CardDescription>
                <Button className="mt-2" onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> 创建训练任务</Button>
              </CardHeader>
            </Card>
          )}
          <div className="space-y-2.5">
            {recent.map((task) => <TaskCard key={task.id} task={task} counts={task.counts} />)}
          </div>
        </section>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2"><Bot className="h-4 w-4 text-primary" /> AI 训练引擎</CardTitle>
            </CardHeader>
            <CardContent className="pt-0">
              <div className="rounded-xl bg-secondary/60 p-4">
                <div className="flex items-center gap-2 text-sm font-medium">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  {config?.mode === 'openai-compatible' ? '云端模型已启用' : '本地离线模式'}
                </div>
                <div className="mt-2 truncate text-xs text-muted-foreground">{config?.model || '使用确定性启发式评估，可随时切换模型。'}</div>
              </div>
              <Link to="/settings" className="mt-3 flex items-center justify-between text-sm font-medium text-primary">
                管理 AI 设置 <ChevronRight className="h-4 w-4" />
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-success" /> 工作流规则</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 pt-0 text-sm">
              <div className="flex gap-3"><span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" /><span>题单由你确认后才开始面试</span></div>
              <div className="flex gap-3"><span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" /><span>回答只来自你的真实输入</span></div>
              <div className="flex gap-3"><span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" /><span>面经和报告保存在本机</span></div>
            </CardContent>
          </Card>

          <div className="rounded-2xl border border-amber-500/15 bg-amber-500/[0.07] p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-amber-800 dark:text-amber-200"><Clock3 className="h-4 w-4" /> 建议的训练节奏</div>
            <p className="mt-2 text-xs leading-relaxed text-amber-900/70 dark:text-amber-100/65">每次完成 6–8 题，再用报告中的七天计划做针对性复练。</p>
          </div>
        </aside>
      </div>

      <Dialog open={open} onClose={() => setOpen(false)} title="新建面试训练任务" wide>
        <div className="space-y-5">
          <div className="rounded-2xl border border-secondary bg-secondary/40 p-4">
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold"><Link2 className="h-4 w-4 text-primary" /> 从招聘平台导入</div>
            <p className="mb-3 text-xs text-muted-foreground">支持 BOSS直聘、智联招聘、51job 和猎聘网页版职位详情页。</p>
            <div className="flex gap-2">
              <Input value={jobUrl} onChange={(event) => setJobUrl(event.target.value)} placeholder="粘贴职位详情页 URL" />
              <Button variant="secondary" onClick={parseJob} disabled={parsing || !jobUrl.trim()}>
                <Wand2 className="h-4 w-4" /> {parsing ? '解析中…' : '解析填充'}
              </Button>
            </div>
            {posting && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                <Badge>{posting.platform}</Badge>
                {[posting.city, posting.salary, posting.experience, posting.education].filter(Boolean).map((value) => <Badge key={value} variant="muted">{value}</Badge>)}
                {posting.warnings.map((warning) => <Badge key={warning} variant="warning">{warning}</Badge>)}
                <span className="text-xs text-muted-foreground">已填入下方表单，请核对后确认创建。</span>
              </div>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium">目标职位 *</label>
              <Input value={form.target_role} onChange={(event) => setForm({ ...form, target_role: event.target.value })} placeholder="如：后端工程师" />
            </div>
            <div>
              <label className="mb-1.5 block text-sm font-medium">公司</label>
              <Input value={form.company} onChange={(event) => setForm({ ...form, company: event.target.value })} placeholder="可选" />
            </div>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium">职位描述 JD *</label>
            <Textarea value={form.jd} onChange={(event) => setForm({ ...form, jd: event.target.value })} rows={7} placeholder="粘贴完整 JD，题目会围绕核心要求和岗位场景生成。" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium">训练难度</label>
              <select className="h-10 w-full rounded-xl border border-input bg-card px-3 text-sm" value={form.difficulty} onChange={(event) => setForm({ ...form, difficulty: event.target.value })}>
                <option value="easy">简单 · 基础表达</option>
                <option value="medium">中等 · 有追问深度</option>
                <option value="hard">困难 · 高压追问</option>
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-sm font-medium">题目数量</label>
              <Input type="number" min={3} max={20} value={form.question_count} onChange={(event) => setForm({ ...form, question_count: Number(event.target.value) })} />
            </div>
          </div>
          {previewErrors.length > 0 && (
            <ul className="rounded-xl border border-destructive/20 bg-destructive/5 p-3 text-sm text-destructive">
              {previewErrors.map((item, index) => <li key={index}>{item}</li>)}
            </ul>
          )}
          <ConfirmBar description="创建后 JD 会保存到本地数据库，可继续导入面经或生成题单。" confirmLabel="确认创建任务" onConfirm={create} busy={creating} />
        </div>
      </Dialog>
    </div>
  )
}

function PlayIcon({ className }: { className?: string }) {
  return <CircleDot className={className} />
}

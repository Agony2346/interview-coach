import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Award, BookOpen, CalendarDays, Download, Gauge, Sparkles, Target, TrendingDown, TrendingUp } from 'lucide-react'
import { api } from '@/lib/api'
import type { Report } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Spinner } from '@/components/ui/spinner'
import { DimensionMeters } from '@/components/charts/DimensionMeters'
import { QuestionBars } from '@/components/charts/QuestionBars'
import { formatTime } from '@/lib/utils'

function readableText(value: unknown): string {
  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (trimmed.startsWith('{')) {
      try {
        const parsed = JSON.parse(trimmed) as Record<string, unknown>
        return String(parsed.summary || parsed.text || parsed.role_fit || parsed.description || parsed.task || value)
      } catch {
        const legacy = trimmed.match(/(?:['\"])?summary(?:['\"])?\s*:\s*['\"]([\s\S]*?)['\"]\s*(?:,|\})/i)
        if (legacy?.[1]) return legacy[1]
        return '岗位匹配结论格式较旧，可在对应训练任务中查看完整报告。'
      }
    }
    return value
  }
  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>
    return String(record.summary || record.text || record.role_fit || record.description || record.task || record.acceptance || '')
  }
  return ''
}


function scoreTone(score: number) {
  if (score >= 75) return 'text-emerald-600 dark:text-emerald-300'
  if (score >= 55) return 'text-amber-600 dark:text-amber-300'
  return 'text-rose-600 dark:text-rose-300'
}

export default function ReportPage() {
  const { taskId = '' } = useParams()
  const fetchReport = useCallback(() => api.report(taskId), [taskId])
  const { data, error } = usePoll(fetchReport, 15_000)
  const report: Report | undefined = data?.report

  if (error && !report) {
    return (
      <div className="py-16 text-center">
        <p className="text-sm text-muted-foreground">报告尚未生成：{error}</p>
        <Link to={`/tasks/${taskId}`} className="mt-4 inline-block"><Button variant="outline">返回任务</Button></Link>
      </div>
    )
  }
  if (!report) return <div className="flex justify-center py-16"><Spinner className="h-6 w-6" /></div>

  const questionData = (report.review ?? []).map((item, index) => ({
    name: `第${index + 1}题${item.score === 0 ? '(跳过)' : ''}`,
    score: item.score,
    skipped: item.score === 0 && (item.missing ?? []).some((m) => m.includes('跳过')),
  }))
  const bestDimension = Object.entries(report.dimensions ?? {}).sort((a, b) => b[1] - a[1])[0]
  const weakestDimension = Object.entries(report.dimensions ?? {}).sort((a, b) => a[1] - b[1])[0]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to={`/tasks/${taskId}`} className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-foreground"><ArrowLeft className="h-4 w-4" /> 返回训练任务</Link>
        <a href={api.reportMdUrl(taskId)} download><Button variant="outline"><Download className="h-4 w-4" /> 下载 Markdown 报告</Button></a>
      </div>

      <section className="relative overflow-hidden rounded-[1.5rem] border border-[#17324b]/10 bg-[#10243a] p-6 text-white shadow-[0_18px_50px_rgba(16,36,58,0.16)] sm:p-8">
        <div className="absolute -right-20 -top-24 h-72 w-72 rounded-full border-[46px] border-amber-300/10" />
        <div className="relative grid gap-7 lg:grid-cols-[1fr_auto] lg:items-center">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge className="border-white/15 bg-white/10 text-teal-100"><Sparkles className="h-3 w-3" /> 模拟面试复盘</Badge>
              <span className="text-xs text-slate-400">{formatTime(report.created_at)}</span>
            </div>
            <h1 className="mt-4 text-3xl font-semibold tracking-tight">你的能力画像与下一步计划</h1>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-300">{readableText(report.role_fit)}</p>
            <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-400">
              <span>评估模型：{report.model}</span>
              <span>提示词：{report.prompt_version || '—'}</span>
              <span>{report.used_ai ? 'AI 评估' : '离线启发式评估'}</span>
            </div>
          </div>
          <div className="flex items-center gap-5 rounded-2xl border border-white/10 bg-white/[0.06] p-5 backdrop-blur-sm">
            <div className={`flex h-24 w-24 items-center justify-center rounded-full border-[7px] border-white/10 bg-white/[0.05] text-4xl font-semibold ${scoreTone(report.overall_score).replace('text-emerald-600 dark:text-emerald-300', 'text-white').replace('text-amber-600 dark:text-amber-300', 'text-amber-200').replace('text-rose-600 dark:text-rose-300', 'text-rose-200')}`}>{Math.round(report.overall_score)}</div>
            <div><div className="flex items-center gap-1.5 text-sm font-medium"><Award className="h-4 w-4 text-amber-300" /> 综合评分</div><div className="mt-1 text-xs text-slate-400">满分 100 · 训练参考分</div></div>
          </div>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-3">
        <Card><CardContent className="p-5"><div className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><TrendingUp className="h-4 w-4 text-emerald-500" /> 最突出能力</div><div className="mt-3 text-xl font-semibold">{bestDimension ? `${bestDimension[0]} · ${bestDimension[1]}` : '—'}</div></CardContent></Card>
        <Card><CardContent className="p-5"><div className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><Gauge className="h-4 w-4 text-amber-500" /> 最需补强</div><div className="mt-3 text-xl font-semibold">{weakestDimension ? `${weakestDimension[0]} · ${weakestDimension[1]}` : '—'}</div></CardContent></Card>
        <Card><CardContent className="p-5"><div className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><BookOpen className="h-4 w-4 text-sky-500" /> 复盘题目</div><div className="mt-3 text-xl font-semibold">{report.review?.length ?? 0} 题</div></CardContent></Card>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><Gauge className="h-4 w-4 text-primary" /> 五维能力</CardTitle><CardDescription>按得分从高到低排列，分数用于定位训练重点。</CardDescription></CardHeader>
          <CardContent><DimensionMeters dimensions={report.dimensions} /></CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><Target className="h-4 w-4 text-primary" /> 逐题得分</CardTitle><CardDescription>灰色表示跳过；悬停可查看每题分数。</CardDescription></CardHeader>
          <CardContent>{questionData.length ? <QuestionBars data={questionData} /> : <p className="py-8 text-center text-sm text-muted-foreground">暂无逐题数据</p>}</CardContent>
        </Card>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <Card className="border-emerald-500/15">
          <CardHeader><CardTitle className="flex items-center gap-2 text-emerald-700 dark:text-emerald-300"><TrendingUp className="h-4 w-4" /> 回答中的优势</CardTitle></CardHeader>
          <CardContent className="space-y-3">{(report.strengths ?? []).map((item, index) => <div key={index} className="flex items-start gap-2.5 rounded-xl bg-emerald-500/[0.055] p-3 text-sm leading-relaxed"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{item}</div>)}</CardContent>
        </Card>
        <Card className="border-rose-500/15">
          <CardHeader><CardTitle className="flex items-center gap-2 text-rose-700 dark:text-rose-300"><TrendingDown className="h-4 w-4" /> 需要补强的薄弱项</CardTitle></CardHeader>
          <CardContent className="space-y-3">{(report.weaknesses ?? []).map((item, index) => <div key={index} className="flex items-start gap-2.5 rounded-xl bg-rose-500/[0.055] p-3 text-sm leading-relaxed"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-rose-500" />{item}</div>)}</CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><BookOpen className="h-4 w-4 text-primary" /> 逐题复盘</CardTitle><CardDescription>结合题目、得分、缺失证据和改进建议回看你的回答。</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {(report.review ?? []).map((item, index) => (
            <div key={item.question_id ?? index} className="rounded-2xl border border-border bg-muted/15 p-4 sm:p-5">
              <div className="flex flex-wrap items-center gap-2"><Badge variant="muted">第 {index + 1} 题</Badge><Badge variant={item.score >= 70 ? 'success' : item.score >= 50 ? 'warning' : 'destructive'}>{item.score} 分</Badge></div>
              <p className="mt-3 text-sm font-medium leading-relaxed">{item.prompt}</p>
              {item.missing?.length > 0 && <div className="mt-3 rounded-xl bg-destructive/[0.045] px-3 py-2 text-xs leading-relaxed text-muted-foreground"><strong className="text-foreground">缺失证据：</strong>{item.missing.join('；')}</div>}
              {item.improvement && <div className="mt-2 rounded-xl bg-primary/[0.045] px-3 py-2 text-xs leading-relaxed text-muted-foreground"><strong className="text-foreground">下一步改进：</strong>{item.improvement}</div>}
            </div>
          ))}
        </CardContent>
      </Card>

      <Card className="overflow-hidden border-primary/15">
        <div className="h-1 bg-gradient-to-r from-amber-400 via-orange-400 to-rose-400" />
        <CardHeader><CardTitle className="flex items-center gap-2"><CalendarDays className="h-4 w-4 text-amber-600" /> 七天练习计划</CardTitle><CardDescription>把复盘变成行动，每项都有明确任务和验收标准。</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {(report.practice_plan ?? []).map((item, index) => (
            <div key={index} className="grid gap-3 rounded-2xl border border-border bg-card p-4 sm:grid-cols-[70px_1fr]">
              <div className="flex h-12 w-12 items-center justify-center self-start rounded-xl bg-amber-500/10 text-sm font-semibold text-amber-700 dark:text-amber-300">{readableText(item.day) || `第 ${index + 1} 项`}</div>
              <div><div className="font-semibold">{item.focus}</div><p className="mt-1 text-sm leading-relaxed text-muted-foreground">{readableText(item.task)}</p><p className="mt-2 text-xs text-muted-foreground"><strong className="text-foreground">验收：</strong>{readableText(item.acceptance) || '暂无验收标准'}</p></div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}

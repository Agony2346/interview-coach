import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, Download, Target, TrendingDown, TrendingUp } from 'lucide-react'
import { api } from '@/lib/api'
import type { Report } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Spinner } from '@/components/ui/spinner'
import { DimensionMeters } from '@/components/charts/DimensionMeters'
import { QuestionBars } from '@/components/charts/QuestionBars'

export default function ReportPage() {
  const { taskId = '' } = useParams()
  const fetchReport = useCallback(() => api.report(taskId), [taskId])
  const { data, error } = usePoll(fetchReport, 15_000)
  const [showSkipped] = useState(true)
  const report: Report | undefined = data?.report

  if (error && !report) {
    return (
      <div className="py-16 text-center">
        <p className="text-sm text-muted-foreground">报告尚未生成：{error}</p>
        <Link to={`/tasks/${taskId}`} className="mt-4 inline-block">
          <Button variant="outline">返回任务</Button>
        </Link>
      </div>
    )
  }
  if (!report) {
    return (
      <div className="flex justify-center py-16">
        <Spinner className="h-6 w-6" />
      </div>
    )
  }

  const questionData = (report.review ?? [])
    .filter((item) => showSkipped || item.score > 0)
    .map((item, index) => {
      const skipped = item.score === 0 && (item.missing ?? []).some((m) => m.includes('跳过'))
      return {
        name: `第${index + 1}题${skipped ? '(跳过)' : ''}`,
        score: item.score,
        skipped,
      }
    })

  return (
    <div>
      <Link to={`/tasks/${taskId}`} className="mb-4 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> 返回任务
      </Link>

      <div className="mb-6 flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">模拟面试报告</h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <Badge variant={report.used_ai ? 'success' : 'muted'}>{report.used_ai ? 'AI 评估' : '离线启发式'}</Badge>
            <span>{report.model}</span>
            <span>提示词 {report.prompt_version || '—'}</span>
          </p>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-4xl font-semibold leading-none">{Math.round(report.overall_score)}</div>
            <div className="text-xs text-muted-foreground">总评 / 100</div>
          </div>
          <a href={api.reportMdUrl(taskId)} download>
            <Button variant="outline">
              <Download className="h-4 w-4" /> Markdown
            </Button>
          </a>
        </div>
      </div>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Target className="h-4 w-4" /> 岗位匹配
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm leading-relaxed">{report.role_fit}</p>
        </CardContent>
      </Card>

      <div className="mb-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">能力维度</CardTitle>
            <CardDescription>五维得分（0-100），由高到低排列</CardDescription>
          </CardHeader>
          <CardContent>
            <DimensionMeters dimensions={report.dimensions} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">逐题得分</CardTitle>
            <CardDescription>灰色为跳过的题目，悬停查看数值</CardDescription>
          </CardHeader>
          <CardContent>
            {questionData.length > 0 ? (
              <QuestionBars data={questionData} />
            ) : (
              <p className="py-8 text-center text-sm text-muted-foreground">暂无逐题数据</p>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="mb-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <TrendingUp className="h-4 w-4 text-success" /> 优势
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-inside list-disc space-y-1.5 text-sm">
              {(report.strengths ?? []).map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <TrendingDown className="h-4 w-4 text-destructive" /> 薄弱项
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-inside list-disc space-y-1.5 text-sm">
              {(report.weaknesses ?? []).map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <Card className="mb-4">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <BookOpen className="h-4 w-4" /> 逐题回顾
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {(report.review ?? []).map((item, index) => (
            <div key={item.question_id ?? index} className="rounded-md border border-border p-4">
              <div className="flex items-center gap-2">
                <Badge variant="muted">第 {index + 1} 题</Badge>
                <Badge variant={item.score >= 60 ? 'success' : item.score > 0 ? 'warning' : 'muted'}>{item.score} 分</Badge>
              </div>
              <p className="mt-2 text-sm">{item.prompt}</p>
              {item.missing?.length > 0 && (
                <p className="mt-1 text-xs text-muted-foreground">缺失：{item.missing.join('；')}</p>
              )}
              {item.improvement && (
                <p className="mt-1 text-xs text-muted-foreground">改进：{item.improvement}</p>
              )}
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">七天练习计划</CardTitle>
          <CardDescription>每项包含任务与验收标准</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {(report.practice_plan ?? []).map((item, index) => (
            <div key={index} className="flex items-start gap-3 rounded-md border border-border p-3">
              <Badge variant="muted" className="shrink-0">{item.day}</Badge>
              <div>
                <div className="text-sm font-medium">{item.focus}</div>
                <div className="text-sm text-muted-foreground">{item.task}</div>
                <div className="text-xs text-muted-foreground">验收：{item.acceptance}</div>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}

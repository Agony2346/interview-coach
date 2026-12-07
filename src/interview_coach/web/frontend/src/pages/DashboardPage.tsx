import { useCallback, useState } from 'react'
import { Link2, Plus, Wand2 } from 'lucide-react'
import { api } from '@/lib/api'
import type { JobPosting, Task } from '@/lib/types'
import { usePoll } from '@/hooks/usePoll'
import { useOperations } from '@/hooks/useOperations'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Dialog } from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/input'
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Spinner } from '@/components/ui/spinner'
import { TaskCard } from '@/components/task/TaskCard'
import { OpBanner } from '@/components/task/OpBanner'
import { ConfirmBar } from '@/components/task/ConfirmBar'

export default function DashboardPage() {
  const fetchState = useCallback(() => api.state(), [])
  const { data, error, refresh } = usePoll(fetchState, 5000)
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
      refresh()
    } catch (err) {
      setPreviewErrors([err instanceof Error ? err.message : String(err)])
    } finally {
      setCreating(false)
    }
  }

  const tasks: Task[] = data?.tasks ?? []

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">面试训练任务</h1>
          <p className="text-sm text-muted-foreground">本地闭环：面经 → 题单 → 问答 → 评分报告</p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          新建任务
        </Button>
      </div>

      <OpBanner ops={ops} />

      {error && <p className="mb-4 text-sm text-destructive">{error}</p>}
      {!data && !error && (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6" />
        </div>
      )}
      {tasks.length === 0 && data && (
        <Card>
          <CardHeader>
            <CardTitle>还没有训练任务</CardTitle>
            <CardDescription>点击「新建任务」，录入目标职位和 JD，开始第一次模拟面试。</CardDescription>
          </CardHeader>
        </Card>
      )}
      <div className="space-y-3">
        {tasks.map((task) => (
          <TaskCard key={task.id} task={task} counts={task.counts} />
        ))}
      </div>

      <Dialog open={open} onClose={() => setOpen(false)} title="新建面试训练任务">
        <div className="space-y-4">
          <div className="rounded-md border border-border bg-muted/40 p-3">
            <label className="mb-1 flex items-center gap-1.5 text-sm font-medium">
              <Link2 className="h-4 w-4" /> 从招聘平台粘贴职位链接（BOSS / 智联 / 51job / 猎聘）
            </label>
            <div className="flex gap-2">
              <Input
                value={jobUrl}
                onChange={(event) => setJobUrl(event.target.value)}
                placeholder="https://www.zhipin.com/job_detail/..."
              />
              <Button variant="secondary" onClick={parseJob} disabled={parsing || !jobUrl.trim()}>
                <Wand2 className="h-4 w-4" />
                {parsing ? '解析中…' : '解析填充'}
              </Button>
            </div>
            {posting && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                <Badge variant="muted">{posting.platform}</Badge>
                {[posting.city, posting.salary, posting.experience, posting.education]
                  .filter(Boolean)
                  .map((value) => (
                    <Badge key={value} variant="default">{value}</Badge>
                  ))}
                {posting.warnings.map((warning) => (
                  <Badge key={warning} variant="warning">{warning}</Badge>
                ))}
                <span className="text-xs text-muted-foreground">已填入表单，请核对后确认创建</span>
              </div>
            )}
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">目标职位 *</label>
            <Input
              value={form.target_role}
              onChange={(event) => setForm({ ...form, target_role: event.target.value })}
              placeholder="如：后端工程师"
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">公司（可选）</label>
            <Input value={form.company} onChange={(event) => setForm({ ...form, company: event.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">职位描述 JD *</label>
            <Textarea
              value={form.jd}
              onChange={(event) => setForm({ ...form, jd: event.target.value })}
              rows={6}
              placeholder="粘贴完整 JD，出题会围绕它的核心要求"
            />
          </div>
          <div className="flex gap-4">
            <div className="flex-1">
              <label className="mb-1 block text-sm font-medium">难度</label>
              <select
                className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                value={form.difficulty}
                onChange={(event) => setForm({ ...form, difficulty: event.target.value })}
              >
                <option value="easy">简单</option>
                <option value="medium">中等</option>
                <option value="hard">困难</option>
              </select>
            </div>
            <div className="flex-1">
              <label className="mb-1 block text-sm font-medium">题目数量</label>
              <Input
                type="number"
                min={3}
                max={20}
                value={form.question_count}
                onChange={(event) => setForm({ ...form, question_count: Number(event.target.value) })}
              />
            </div>
          </div>
          {previewErrors.length > 0 && (
            <ul className="list-inside list-disc text-sm text-destructive">
              {previewErrors.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          )}
          <ConfirmBar
            description="创建任务会把 JD 保存到本地数据库。核对无误后点击确认。"
            confirmLabel="确认创建任务"
            onConfirm={create}
            busy={creating}
          />
        </div>
      </Dialog>
    </div>
  )
}

import { Link } from 'react-router-dom'
import { ArrowUpRight, Building2, CircleDot, Clock3, MapPin, Sparkles } from 'lucide-react'
import type { Task, TaskCounts } from '@/lib/types'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { STATUS_LABELS, cn, formatTime } from '@/lib/utils'

const STATUS_VARIANT: Record<string, 'success' | 'warning' | 'muted' | 'destructive' | 'default'> = {
  completed: 'success',
  report_ready: 'success',
  interviewing: 'warning',
  blueprint_ready: 'warning',
  failed: 'destructive',
  draft: 'muted',
  sources_ready: 'muted',
}

export function TaskCard({ task, counts }: { task: Task; counts?: TaskCounts }) {
  const total = counts?.questions ?? task.question_count ?? 0
  const done = counts?.resolved ?? 0
  const progress = total ? Math.round((done / total) * 100) : 0
  return (
    <Link to={`/tasks/${task.id}`} className="block">
      <Card className="group overflow-hidden transition-all hover:-translate-y-0.5 hover:border-primary/25 hover:shadow-[0_12px_34px_rgba(21,35,48,0.07)]">
        <CardContent className="p-0">
          <div className="flex items-stretch">
            <div className="w-1.5 shrink-0 bg-gradient-to-b from-teal-400 to-cyan-600 opacity-70" />
            <div className="min-w-0 flex-1 p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold tracking-tight">{task.target_role}</span>
                    <Badge variant={STATUS_VARIANT[task.status] ?? 'default'}>{STATUS_LABELS[task.status] ?? task.status}</Badge>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                    {task.company && <span className="inline-flex items-center gap-1"><Building2 className="h-3 w-3" /> {task.company}</span>}
                    {task.city && <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" /> {task.city}</span>}
                    <span className="inline-flex items-center gap-1"><Clock3 className="h-3 w-3" /> {formatTime(task.updated_at)}</span>
                  </div>
                </div>
                <ArrowUpRight className="h-4 w-4 text-muted-foreground transition-all group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary" />
              </div>

              <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                <div className="flex flex-wrap items-center gap-4 text-xs">
                  <span className="inline-flex items-center gap-1.5"><CircleDot className="h-3 w-3 text-amber-500" /> 来源 <strong className="text-foreground">{counts?.sources ?? 0}</strong></span>
                  <span className="inline-flex items-center gap-1.5"><Sparkles className="h-3 w-3 text-sky-500" /> 题目 <strong className="text-foreground">{total}</strong></span>
                  <span className="inline-flex items-center gap-1.5 text-muted-foreground">已处理 <strong className="text-foreground">{done}/{total}</strong></span>
                </div>
                <div className="flex items-center gap-2 sm:w-44">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                    <div className={cn('h-full rounded-full transition-all', progress === 100 ? 'bg-success' : 'bg-primary')} style={{ width: `${progress}%` }} />
                  </div>
                  <span className="w-8 text-right text-[11px] font-semibold text-muted-foreground">{progress}%</span>
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </Link>
  )
}

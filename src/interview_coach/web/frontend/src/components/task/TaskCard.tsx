import { Link } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import type { Task, TaskCounts } from '@/lib/types'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { STATUS_LABELS, formatTime } from '@/lib/utils'

const STATUS_VARIANT: Record<string, 'success' | 'warning' | 'muted' | 'destructive' | 'default'> = {
  completed: 'success',
  interviewing: 'warning',
  blueprint_ready: 'warning',
  failed: 'destructive',
  draft: 'muted',
  sources_ready: 'muted',
}

export function TaskCard({ task, counts }: { task: Task; counts?: TaskCounts }) {
  return (
    <Link to={`/tasks/${task.id}`}>
      <Card className="transition-shadow hover:shadow-md">
        <CardContent className="flex items-center gap-4 p-4">
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <span className="font-medium">{task.target_role}</span>
              {task.company && <Badge variant="muted">{task.company}</Badge>}
              <Badge variant={STATUS_VARIANT[task.status] ?? 'default'}>
                {STATUS_LABELS[task.status] ?? task.status}
              </Badge>
            </div>
            <div className="mt-1 flex gap-3 text-xs text-muted-foreground">
              <span>难度 {task.difficulty}</span>
              {counts && (
                <>
                  <span>来源 {counts.sources}</span>
                  <span>题目 {counts.questions}</span>
                  <span>已答 {counts.resolved}</span>
                </>
              )}
              <span>更新 {formatTime(task.updated_at)}</span>
            </div>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground" />
        </CardContent>
      </Card>
    </Link>
  )
}

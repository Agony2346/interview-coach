import { Sparkles } from 'lucide-react'
import type { Question } from '@/lib/types'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const DIFFICULTY_VARIANT: Record<string, 'success' | 'warning' | 'destructive' | 'muted'> = {
  easy: 'success',
  medium: 'warning',
  hard: 'destructive',
}

export function BlueprintReview({ questions }: { questions: Question[] }) {
  if (questions.length === 0) {
    return <p className="py-6 text-center text-sm text-muted-foreground">题单尚未生成</p>
  }
  return (
    <div className="space-y-2">
      {questions.map((question) => (
        <Card key={question.id}>
          <CardHeader className="p-4 pb-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-muted-foreground">#{question.ordinal}</span>
              <Badge variant="muted">{question.topic}</Badge>
              <Badge variant={DIFFICULTY_VARIANT[question.difficulty] ?? 'muted'}>{question.difficulty}</Badge>
              <Badge variant={question.status === 'evaluated' ? 'success' : 'default'}>
                {question.status === 'evaluated' ? '已评分' : question.status === 'skipped' ? '已跳过' : '待回答'}
              </Badge>
            </div>
            <CardTitle className="mt-1 text-sm font-normal leading-relaxed">{question.prompt}</CardTitle>
          </CardHeader>
          {question.expected_signals.length > 0 && (
            <CardContent className="p-4 pt-1">
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                <Sparkles className="h-3 w-3" />
                观察信号：
                {question.expected_signals.map((signal, index) => (
                  <Badge key={index} variant="muted">{signal}</Badge>
                ))}
              </div>
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  )
}

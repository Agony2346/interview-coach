import type { Evaluation } from '@/lib/types'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/spinner'
import { DIMENSION_LABELS } from '@/lib/utils'

export function EvalPanel({ evaluation }: { evaluation: Evaluation }) {
  return (
    <Card>
      <CardHeader className="p-4 pb-2">
        <div className="flex items-center gap-2">
          <CardTitle className="text-sm">评分结果</CardTitle>
          <Badge variant={evaluation.score >= 60 ? 'success' : evaluation.score >= 40 ? 'warning' : 'destructive'}>
            {evaluation.score} 分
          </Badge>
          {evaluation.insufficient_evidence && <Badge variant="warning">证据不足</Badge>}
          <span className="ml-auto text-xs text-muted-foreground">{evaluation.model}</span>
        </div>
      </CardHeader>
      <CardContent className="space-y-3 p-4 pt-0">
        {Object.entries(evaluation.dimensions).map(([name, dim]) => (
          <div key={name}>
            <div className="mb-1 flex justify-between text-xs">
              <span>{DIMENSION_LABELS[name] ?? name}</span>
              <span className="text-muted-foreground">{dim.score}</span>
            </div>
            <Progress value={dim.score} />
            {dim.evidence && <p className="mt-0.5 text-xs text-muted-foreground">{dim.evidence}</p>}
          </div>
        ))}
        {evaluation.missing.length > 0 && (
          <div className="text-xs">
            <div className="mb-1 font-medium">缺失点</div>
            <ul className="list-inside list-disc space-y-0.5 text-muted-foreground">
              {evaluation.missing.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="text-xs">
          <div className="mb-1 font-medium">改进建议</div>
          <p className="text-muted-foreground">{evaluation.improvement}</p>
        </div>
      </CardContent>
    </Card>
  )
}

import { FileText, Globe, Trash2 } from 'lucide-react'
import type { Source } from '@/lib/types'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatTime } from '@/lib/utils'

export function SourceList({ sources }: { sources: Source[] }) {
  if (sources.length === 0) {
    return <p className="py-6 text-center text-sm text-muted-foreground">还没有导入任何面经来源</p>
  }
  return (
    <div className="space-y-2">
      {sources.map((source) => (
        <Card key={source.id}>
          <CardHeader className="p-4 pb-2">
            <div className="flex items-center gap-2">
              {source.kind === 'nowcoder_user_session' ? (
                <Globe className="h-4 w-4 text-info" />
              ) : (
                <FileText className="h-4 w-4 text-muted-foreground" />
              )}
              <CardTitle className="text-sm">{source.title}</CardTitle>
              <Badge variant="muted">{source.kind}</Badge>
              <span className="ml-auto text-xs text-muted-foreground">
                质量 {Math.round(source.quality_score * 100)}% · {formatTime(source.collected_at)}
              </span>
            </div>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            <p className="line-clamp-2 text-xs text-muted-foreground">{source.raw_text.slice(0, 160)}…</p>
            {source.rights_note && (
              <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                <Trash2 className="h-3 w-3" />
                {source.rights_note}
              </p>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

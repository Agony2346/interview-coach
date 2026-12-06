import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/input'

/** The answer textarea is the user's own voice — no generation shortcuts. */
export function AnswerBox({
  onSubmit,
  onSkip,
  busy,
}: {
  onSubmit: (text: string) => void
  onSkip: () => void
  busy: boolean
}) {
  const [text, setText] = useState('')
  return (
    <div className="space-y-2">
      <Textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder="请像真实面试一样作答：结论—方案—权衡—结果。回答只能由你亲自输入。"
        rows={6}
        disabled={busy}
      />
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">{text.length} 字</span>
        <div className="flex gap-2">
          <Button variant="outline" onClick={onSkip} disabled={busy}>
            跳过此题
          </Button>
          <Button onClick={() => text.trim() && onSubmit(text)} disabled={busy || !text.trim()}>
            {busy ? '评分中…（约 10-40 秒）' : '提交回答并评分'}
          </Button>
        </div>
      </div>
    </div>
  )
}

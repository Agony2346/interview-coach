import { useState } from 'react'
import { Lightbulb, PenLine } from 'lucide-react'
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
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-medium"><PenLine className="h-4 w-4 text-primary" /> 你的回答</div>
        <span className="text-xs text-muted-foreground">{text.length} 字</span>
      </div>
      <Textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder="像真实面试一样作答。建议按“结论 → 方案 → 权衡 → 结果”组织，先讲清判断，再补例子。"
        rows={8}
        disabled={busy}
        className="min-h-44 border-primary/15 bg-background/65 text-[15px] leading-7 focus-visible:ring-primary/30"
      />
      <div className="flex items-start gap-2 rounded-xl bg-amber-500/[0.07] px-3 py-2 text-xs leading-relaxed text-amber-800 dark:text-amber-200">
        <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        回答只能由你本人输入。系统会保存原文，并按知识、问题解决、证据、表达和岗位匹配评分。
      </div>
      <div className="flex items-center justify-end gap-2">
        <Button variant="ghost" onClick={onSkip} disabled={busy}>跳过此题</Button>
        <Button onClick={() => text.trim() && onSubmit(text)} disabled={busy || !text.trim()}>
          {busy ? '评分中…（约 10–40 秒）' : '提交回答并评分'}
        </Button>
      </div>
    </div>
  )
}

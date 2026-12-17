import type { ReactNode } from 'react'
import { ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'

/** Human-in-the-loop gate bar: the action button IS the user's confirmation. */
export function ConfirmBar({
  description,
  confirmLabel,
  onConfirm,
  disabled,
  busy,
  destructive,
  children,
}: {
  description: string
  confirmLabel: string
  onConfirm: () => void
  disabled?: boolean
  busy?: boolean
  destructive?: boolean
  children?: ReactNode
}) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-primary/20 bg-gradient-to-r from-secondary/80 to-card px-4 py-4 sm:flex-row sm:items-center">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
        <ShieldCheck className="h-4 w-4" />
      </div>
      <span className="flex-1 text-sm leading-relaxed">{description}</span>
      {children}
      <Button variant={destructive ? 'destructive' : 'default'} onClick={onConfirm} disabled={disabled || busy} className="sm:min-w-32">
        {busy ? '处理中…' : confirmLabel}
      </Button>
    </div>
  )
}

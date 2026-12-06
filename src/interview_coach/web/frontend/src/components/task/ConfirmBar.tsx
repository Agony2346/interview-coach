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
    <div className="flex items-center gap-3 rounded-md border border-primary/30 bg-primary/5 px-4 py-3">
      <ShieldCheck className="h-4 w-4 shrink-0 text-primary" />
      <span className="flex-1 text-sm">{description}</span>
      {children}
      <Button variant={destructive ? 'destructive' : 'default'} onClick={onConfirm} disabled={disabled || busy}>
        {busy ? '处理中…' : confirmLabel}
      </Button>
    </div>
  )
}

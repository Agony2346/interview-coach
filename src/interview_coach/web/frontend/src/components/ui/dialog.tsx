import type { ReactNode } from 'react'
import { X } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Button } from './button'

export function Dialog({
  open,
  onClose,
  title,
  children,
  wide,
}: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  wide?: boolean
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6">
      <div className="absolute inset-0 bg-[#0b1727]/65 backdrop-blur-[3px]" onClick={onClose} role="presentation" />
      <div
        role="dialog"
        aria-modal="true"
        className={cn('relative z-10 max-h-[90vh] w-full overflow-y-auto rounded-2xl border border-border bg-card p-5 shadow-[0_28px_90px_rgba(5,15,28,0.3)] sm:p-7', wide ? 'max-w-4xl' : 'max-w-lg')}
      >
        <div className="mb-5 flex items-center justify-between gap-4 border-b border-border/70 pb-4">
          <div><div className="text-[10px] font-semibold uppercase tracking-[0.18em] text-primary">InterviewCoach</div><h2 className="mt-1 text-xl font-semibold tracking-tight">{title}</h2></div>
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="关闭"><X className="h-4 w-4" /></Button>
        </div>
        {children}
      </div>
    </div>
  )
}

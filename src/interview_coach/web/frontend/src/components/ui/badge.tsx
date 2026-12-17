import type { HTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

const styles: Record<string, string> = {
  default: 'bg-primary/10 text-primary border-primary/15',
  success: 'bg-emerald-500/10 text-emerald-700 border-emerald-500/20 dark:text-emerald-300',
  warning: 'bg-amber-500/10 text-amber-800 border-amber-500/20 dark:text-amber-200',
  destructive: 'bg-destructive/10 text-destructive border-destructive/20',
  muted: 'bg-muted/80 text-muted-foreground border-border',
}

export function Badge({
  variant = 'default',
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { variant?: keyof typeof styles }) {
  return (
    <span
      className={cn('inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide', styles[variant], className)}
      {...props}
    />
  )
}

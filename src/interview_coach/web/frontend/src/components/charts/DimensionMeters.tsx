import { DIMENSION_LABELS } from '@/lib/utils'

/**
 * Five-dimension ability profile as a meter list (name + bar + figure per row).
 * Form per dataviz skill: ratios per named row against their 0-100 limit.
 * Single hue (primary) since the bars encode magnitude, not identity.
 */
export function DimensionMeters({ dimensions }: { dimensions: Record<string, number> }) {
  const entries = Object.entries(dimensions).sort((a, b) => b[1] - a[1])
  return (
    <div className="space-y-3">
      {entries.map(([name, value]) => (
        <div key={name} className="flex items-center gap-3">
          <span className="w-20 shrink-0 text-sm text-foreground">{DIMENSION_LABELS[name] ?? name}</span>
          <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary"
              style={{ width: `${Math.max(2, value)}%` }}
            />
          </div>
          <span className="w-10 text-right text-sm font-medium text-foreground">{value}</span>
        </div>
      ))}
    </div>
  )
}

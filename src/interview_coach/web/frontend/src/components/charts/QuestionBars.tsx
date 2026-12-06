import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export interface QuestionScore {
  name: string
  score: number
  skipped: boolean
}

/**
 * Per-question scores as a column chart: single hue (magnitude, not identity),
 * thin marks with rounded data-ends, recessive grid, hover tooltip.
 * Skipped questions use the muted surface so absence reads as absence.
 */
export function QuestionBars({ data }: { data: QuestionScore[] }) {
  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: -16 }} barCategoryGap="28%">
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis
            dataKey="name"
            tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
            axisLine={{ stroke: 'hsl(var(--border))' }}
            tickLine={false}
          />
          <YAxis
            domain={[0, 100]}
            tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: 'hsl(var(--muted))', opacity: 0.4 }}
            contentStyle={{
              background: 'hsl(var(--card))',
              border: '1px solid hsl(var(--border))',
              borderRadius: 8,
              color: 'hsl(var(--foreground))',
              fontSize: 12,
            }}
            formatter={(value: number) => [`${value} 分`, '得分']}
          />
          <Bar dataKey="score" radius={[4, 4, 0, 0]} maxBarSize={36}>
            {data.map((item, index) => (
              <Cell key={index} fill={item.skipped ? 'hsl(var(--muted-foreground))' : 'hsl(var(--primary))'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

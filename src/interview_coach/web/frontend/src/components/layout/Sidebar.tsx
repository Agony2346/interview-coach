import { NavLink } from 'react-router-dom'
import { BarChart3, LayoutDashboard, Settings, Target } from 'lucide-react'
import { cn } from '@/lib/utils'
import { ThemeToggle } from './ThemeToggle'

const links = [
  { to: '/', label: '任务面板', icon: LayoutDashboard, end: true },
  { to: '/settings', label: '设置', icon: Settings },
]

export function Sidebar() {
  return (
    <aside className="flex w-56 flex-col border-r border-border bg-card">
      <div className="flex items-center gap-2 px-5 py-6">
        <Target className="h-6 w-6 text-primary" />
        <div>
          <div className="text-sm font-semibold leading-tight">InterviewCoach</div>
          <div className="text-xs text-muted-foreground">面试训练工作台</div>
        </div>
      </div>
      <nav className="flex-1 space-y-1 px-3">
        {links.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                isActive ? 'bg-primary/10 text-primary' : 'text-muted-foreground hover:bg-accent hover:text-foreground',
              )
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="flex items-center justify-between border-t border-border px-5 py-4">
        <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <BarChart3 className="h-3.5 w-3.5" />
          本地数据 · 人工确认
        </span>
        <ThemeToggle />
      </div>
    </aside>
  )
}

import { NavLink } from 'react-router-dom'
import { BarChart3, BookOpen, LayoutDashboard, LockKeyhole, Settings, Sparkles, Target } from 'lucide-react'
import { cn } from '@/lib/utils'
import { ThemeToggle } from './ThemeToggle'

const links = [
  { to: '/', label: '工作总览', short: '总览', hint: '任务与进度', icon: LayoutDashboard, end: true },
  { to: '/library', label: '面经与能力', short: '能力', hint: '来源与训练资产', icon: BookOpen },
  { to: '/settings', label: '设置与数据', short: '设置', hint: 'AI 与本地数据', icon: Settings },
]

export function Sidebar() {
  return (
    <aside className="relative z-40 flex w-full min-w-0 shrink-0 flex-col overflow-hidden bg-[#101b2d] text-slate-300 lg:fixed lg:inset-y-0 lg:left-0 lg:h-screen lg:w-64">
      <div className="relative flex items-center justify-between px-4 pb-4 pt-4 lg:px-6 lg:pb-6 lg:pt-6">
        <div className="absolute -right-8 -top-10 h-32 w-32 rounded-full bg-teal-400/15 blur-2xl" />
        <div className="relative flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-teal-300 to-cyan-500 text-slate-950 shadow-lg shadow-cyan-500/20 lg:h-10 lg:w-10">
            <Target className="h-5 w-5" strokeWidth={2.4} />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white lg:text-[15px]">InterviewCoach</div>
            <div className="mt-0.5 text-[10px] tracking-wide text-slate-400 lg:text-[11px]">AI 面试训练工作台</div>
          </div>
        </div>
        <div className="relative lg:hidden"><ThemeToggle /></div>
      </div>

      <div className="hidden px-6 pb-3 pt-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500 lg:block">Workspace</div>
      <nav className="grid w-full min-w-0 grid-cols-3 gap-1.5 px-2 pb-3 lg:flex lg:flex-col lg:gap-2 lg:px-3 lg:pb-0">
        {links.map(({ to, label, short, hint, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                'group flex min-w-0 items-center justify-center gap-1 rounded-xl px-1 py-2 text-[11px] transition-all sm:gap-2 sm:px-2 sm:text-xs lg:w-full lg:justify-start lg:gap-3 lg:px-3 lg:py-2.5 lg:text-sm',
                isActive
                  ? 'bg-white/10 text-white shadow-sm ring-1 ring-white/10'
                  : 'text-slate-400 hover:bg-white/5 hover:text-slate-100',
              )
            }
          >
            {({ isActive }) => (
              <>
                <span className={cn('flex h-7 w-7 shrink-0 items-center justify-center rounded-lg transition-colors lg:h-8 lg:w-8', isActive ? 'bg-teal-300 text-slate-950' : 'bg-white/5 text-slate-400 group-hover:text-teal-200')}>
                  <Icon className="h-4 w-4" />
                </span>
                <span className="min-w-0">
                  <span className="block whitespace-nowrap font-medium leading-tight lg:hidden">{short}</span>
                  <span className="hidden whitespace-nowrap font-medium leading-tight lg:block">{label}</span>
                  <span className="mt-0.5 hidden truncate text-[11px] text-slate-500 group-hover:text-slate-400 lg:block">{hint}</span>
                </span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="flex-1" />

      <div className="mx-3 mb-3 mt-3 hidden rounded-2xl border border-white/10 bg-white/[0.045] px-4 py-5 lg:block">
        <div className="flex flex-col items-center text-center">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-300/10 text-teal-200 ring-1 ring-teal-300/15">
            <LockKeyhole className="h-4 w-4" />
          </div>
          <div className="mt-3 flex items-center justify-center gap-1.5 text-xs font-semibold text-teal-100">
            <Sparkles className="h-3.5 w-3.5" /> 本地优先
          </div>
          <p className="mt-2 max-w-[11rem] text-center text-[11px] leading-5 text-slate-400">
            关键步骤由你确认，回答和报告保存在本机 SQLite。
          </p>
        </div>
        <div className="mt-4 grid grid-cols-2 divide-x divide-white/10 border-t border-white/10 pt-3">
          <div className="flex flex-col items-center justify-center py-0.5">
            <span className="text-[10px] text-slate-500">数据存储</span>
            <span className="mt-1 flex items-center gap-1 text-[11px] font-medium text-slate-300"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> 本地</span>
          </div>
          <div className="flex flex-col items-center justify-center py-0.5">
            <span className="text-[10px] text-slate-500">操作确认</span>
            <span className="mt-1 text-[11px] font-medium text-slate-300">人工</span>
          </div>
        </div>
      </div>

      <div className="hidden items-center justify-between border-t border-white/10 px-5 py-3.5 lg:flex">
        <span className="flex items-center gap-1.5 text-[11px] text-slate-500">
          <BarChart3 className="h-3.5 w-3.5" /> 本地数据 · 人工确认
        </span>
        <ThemeToggle />
      </div>
    </aside>
  )
}

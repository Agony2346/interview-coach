import { Route, Routes } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import { ParticleBackdrop } from '@/components/layout/ParticleBackdrop'
import DashboardPage from '@/pages/DashboardPage'
import LibraryPage from '@/pages/LibraryPage'
import TaskDetailPage from '@/pages/TaskDetailPage'
import ReportPage from '@/pages/ReportPage'
import SettingsPage from '@/pages/SettingsPage'

export default function App() {
  return (
    <div className="relative isolate min-h-screen min-w-0 overflow-x-clip bg-transparent">`n      <ParticleBackdrop />
      <Sidebar />
      <main className="relative z-10 min-w-0 overflow-x-hidden lg:pl-64">
        <div className="mx-auto max-w-[1440px] min-w-0 px-4 py-5 sm:px-8 sm:py-8 xl:px-10">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/library" element={<LibraryPage />} />
            <Route path="/tasks/:taskId" element={<TaskDetailPage />} />
            <Route path="/tasks/:taskId/report" element={<ReportPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </div>
      </main>
    </div>
  )
}

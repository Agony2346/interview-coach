import { Route, Routes } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import DashboardPage from '@/pages/DashboardPage'
import LibraryPage from '@/pages/LibraryPage'
import TaskDetailPage from '@/pages/TaskDetailPage'
import ReportPage from '@/pages/ReportPage'
import SettingsPage from '@/pages/SettingsPage'

export default function App() {
  return (
    <div className="min-h-screen min-w-0 overflow-x-hidden bg-background lg:flex">
      <Sidebar />
      <main className="min-w-0 flex-1 overflow-x-hidden">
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

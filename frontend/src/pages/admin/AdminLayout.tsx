import { Link, Outlet, useLocation } from 'react-router-dom'
import { BarChart3, ClipboardList, Printer, Sliders, Users } from 'lucide-react'

const ADMIN_TABS = [
  { to: '/admin', label: 'Overview & Config', icon: BarChart3 },
  { to: '/admin/participants', label: 'Participants & Exclusions', icon: Users },
  { to: '/admin/matching', label: 'Matching Control', icon: Sliders },
  { to: '/admin/print', label: 'Print Cards & Tables', icon: Printer },
  { to: '/admin/audit-feedback', label: 'Feedback & Audit', icon: ClipboardList },
]

export function AdminLayout() {
  const location = useLocation()
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div>
          <span className="text-xs font-semibold uppercase tracking-widest text-aiesec-blue">
            Organiser Control Centre
          </span>
          <h1 className="font-serif text-3xl font-semibold text-teal-deep">Beyond the Bio Admin</h1>
        </div>
        <nav className="flex flex-wrap gap-2" aria-label="Admin sections">
          {ADMIN_TABS.map((tab) => {
            const active = location.pathname === tab.to
            return (
              <Link
                key={tab.to}
                to={tab.to}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                  active
                    ? 'bg-teal-deep text-cream-50 border-teal-deep'
                    : 'bg-cream-50 text-teal-deep border-cream-300 hover:bg-cream-200'
                }`}
              >
                <tab.icon className="w-4 h-4" />
                {tab.label}
              </Link>
            )
          })}
        </nav>
      </div>
      <Outlet />
    </div>
  )
}

import { NavLink } from 'react-router-dom'
import { Activity, AlertTriangle, BarChart3, LayoutDashboard, MessageSquareText } from 'lucide-react'
import { PulseLine } from './PulseLine'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/incidents', label: 'Incidents', icon: AlertTriangle },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/evaluation', label: 'Evaluation', icon: Activity },
  { to: '/copilot', label: 'Copilot', icon: MessageSquareText },
]

export function Sidebar({ merchantName, connected }: { merchantName: string; connected: boolean }) {
  return (
    <aside className="flex h-full w-60 flex-col border-r border-ink-line bg-ink px-4 py-6">
      <div className="px-2">
        <div className="font-display text-xl font-semibold tracking-tight text-cream">
          Pulse<span className="text-amber">Guard</span>
        </div>
        <div className="mt-1 text-xs text-cream-dim">AI fraud intelligence</div>
      </div>

      <nav className="mt-8 flex flex-1 flex-col gap-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
                isActive
                  ? 'bg-amber/10 text-amber'
                  : 'text-cream-dim hover:bg-ink-raised hover:text-cream'
              }`
            }
          >
            <Icon size={16} strokeWidth={2} />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="rounded-lg border border-ink-line bg-ink-raised px-3 py-3">
        <div className="text-sm text-cream">{merchantName}</div>
        <div className="mt-1 flex items-center gap-1.5 text-xs text-cream-dim">
          <span className={`h-1.5 w-1.5 rounded-full ${connected ? 'bg-moss' : 'bg-ember'}`} />
          {connected ? 'System operational' : 'Reconnecting…'}
        </div>
        <div className="mt-2 opacity-70">
          <PulseLine width={200} height={28} strokeWidth={1.5} />
        </div>
      </div>
    </aside>
  )
}

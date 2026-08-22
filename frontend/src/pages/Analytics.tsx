import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../services/api'
import type { Incident } from '../types/api'

const SEVERITY_COLORS: Record<string, string> = {
  LOW: '#7A9471',
  MEDIUM: '#E3A857',
  HIGH: '#C2542E',
  CRITICAL: '#8f3620',
}

export function Analytics() {
  const [incidents, setIncidents] = useState<Incident[]>([])

  useEffect(() => {
    api.incidents().then(setIncidents)
  }, [])

  const severityBreakdown = useMemo(() => {
    const counts: Record<string, number> = { LOW: 0, MEDIUM: 0, HIGH: 0, CRITICAL: 0 }
    for (const i of incidents) counts[i.severity] = (counts[i.severity] ?? 0) + 1
    return Object.entries(counts).map(([severity, count]) => ({ severity, count }))
  }, [incidents])

  const perDay = useMemo(() => {
    const counts = new Map<string, number>()
    for (const i of incidents) {
      const day = new Date(i.window_start).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
      counts.set(day, (counts.get(day) ?? 0) + 1)
    }
    return Array.from(counts.entries()).map(([day, count]) => ({ day, count }))
  }, [incidents])

  const statusBreakdown = useMemo(() => {
    const counts: Record<string, number> = {}
    for (const i of incidents) counts[i.status] = (counts[i.status] ?? 0) + 1
    return counts
  }, [incidents])

  return (
    <div className="mx-auto max-w-6xl px-8 py-10">
      <h1 className="font-display text-2xl font-medium text-cream">Analytics</h1>
      <p className="mt-1 text-sm text-cream-dim">Breakdown of every incident PulseGuard has raised so far.</p>

      <div className="mt-6 grid grid-cols-2 gap-6">
        <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
          <div className="text-sm font-medium text-cream">Incidents by severity</div>
          <div className="mt-4 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityBreakdown}>
                <CartesianGrid stroke="rgba(242,233,220,0.06)" vertical={false} />
                <XAxis dataKey="severity" tick={{ fill: '#9B9384', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#9B9384', fontSize: 11 }} axisLine={false} tickLine={false} width={28} allowDecimals={false} />
                <Tooltip contentStyle={{ background: '#15130F', border: '1px solid rgba(242,233,220,0.12)', borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {severityBreakdown.map((entry) => (
                    <Cell key={entry.severity} fill={SEVERITY_COLORS[entry.severity]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
          <div className="text-sm font-medium text-cream">Incidents per day</div>
          <div className="mt-4 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perDay}>
                <CartesianGrid stroke="rgba(242,233,220,0.06)" vertical={false} />
                <XAxis dataKey="day" tick={{ fill: '#9B9384', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#9B9384', fontSize: 11 }} axisLine={false} tickLine={false} width={28} allowDecimals={false} />
                <Tooltip contentStyle={{ background: '#15130F', border: '1px solid rgba(242,233,220,0.12)', borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="count" fill="#E3A857" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="text-sm font-medium text-cream">By status</div>
        <div className="mt-3 flex gap-6">
          {Object.entries(statusBreakdown).map(([status, count]) => (
            <div key={status}>
              <div className="font-display text-2xl text-cream">{count}</div>
              <div className="text-xs text-cream-dim">{status.replace('_', ' ')}</div>
            </div>
          ))}
          {incidents.length === 0 && <div className="text-sm text-cream-dim">No incidents yet.</div>}
        </div>
      </div>
    </div>
  )
}

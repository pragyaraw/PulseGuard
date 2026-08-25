import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AlertCircle, Loader2 } from 'lucide-react'
import { api } from '../services/api'
import type { Incident } from '../types/api'

const SEVERITY_COLORS: Record<string, string> = {
  LOW: '#7A9471',
  MEDIUM: '#E3A857',
  HIGH: '#C2542E',
  CRITICAL: '#8f3620',
}

const STATUS_ORDER = ['NEW', 'ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE'] as const
const STATUS_LABELS: Record<string, string> = {
  NEW: 'New',
  ACKNOWLEDGED: 'Acknowledged',
  RESOLVED: 'Resolved',
  FALSE_POSITIVE: 'False positive',
}
const STATUS_COLORS: Record<string, string> = {
  NEW: '#C2542E',
  ACKNOWLEDGED: '#E3A857',
  RESOLVED: '#7A9471',
  FALSE_POSITIVE: '#9B9384',
}

export function Analytics() {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = () => {
    setLoading(true)
    api
      .incidents()
      .then((list) => {
        setIncidents(list)
        setError(null)
      })
      .catch(() => setError('Unable to load incidents. Check that the backend is running, then retry.'))
      .finally(() => setLoading(false))
  }

  useEffect(load, [])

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
    const counts: Record<string, number> = { NEW: 0, ACKNOWLEDGED: 0, RESOLVED: 0, FALSE_POSITIVE: 0 }
    for (const i of incidents) counts[i.status] = (counts[i.status] ?? 0) + 1
    return counts
  }, [incidents])

  const totalIncidents = incidents.length

  return (
    <div className="mx-auto max-w-6xl px-8 py-10">
      <h1 className="font-display text-2xl font-medium text-cream">Analytics</h1>
      <p className="mt-1 text-sm text-cream-dim">Breakdown of every incident PulseGuard has raised so far.</p>

      {error && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-ember/30 bg-ember/10 px-4 py-2.5 text-sm text-ember">
          <AlertCircle size={15} />
          {error}
          <button onClick={load} className="ml-auto underline decoration-ember/40 underline-offset-2">
            Retry
          </button>
        </div>
      )}
      {loading && !error && (
        <div className="mt-6 flex items-center gap-2 text-sm text-cream-dim">
          <Loader2 size={15} className="animate-spin" /> Loading analytics
        </div>
      )}

      {!loading && !error && (
      <>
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
        <div className="text-sm font-medium text-cream">Incidents by status</div>
        {totalIncidents === 0 ? (
          <div className="mt-3 text-sm text-cream-dim">No incidents yet.</div>
        ) : (
          <>
            <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-ink">
              {STATUS_ORDER.map((status) => {
                const count = statusBreakdown[status] ?? 0
                if (count === 0) return null
                const widthPct = (count / totalIncidents) * 100
                return (
                  <div
                    key={status}
                    style={{ width: `${widthPct}%`, backgroundColor: STATUS_COLORS[status] }}
                    title={`${STATUS_LABELS[status]}: ${count}`}
                  />
                )
              })}
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
              {STATUS_ORDER.map((status) => (
                <div key={status} className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: STATUS_COLORS[status] }} />
                  <div>
                    <div className="font-display text-xl text-cream">{statusBreakdown[status] ?? 0}</div>
                    <div className="text-xs text-cream-dim">{STATUS_LABELS[status]}</div>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
      </>
      )}
    </div>
  )
}

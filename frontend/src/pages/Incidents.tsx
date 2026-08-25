import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, Loader2 } from 'lucide-react'
import { api } from '../services/api'
import { SeverityBadge, StatusBadge } from '../components/SeverityBadge'
import { useLiveEvents } from '../hooks/useLiveEvents'
import type { Incident } from '../types/api'

const STATUS_FILTERS = ['ALL', 'NEW', 'ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE']

export function Incidents() {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [filter, setFilter] = useState('ALL')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const data = await api.incidents(filter === 'ALL' ? undefined : filter)
      setIncidents(data)
      setError(null)
    } catch (e) {
      setError('Unable to load incidents. Check that the backend is running, then retry.')
    } finally {
      setLoading(false)
    }
  }, [filter])

  useEffect(() => {
    refresh()
  }, [refresh])

  useLiveEvents(() => {
    refresh()
  })

  return (
    <div className="mx-auto max-w-6xl px-8 py-10">
      <div className="flex items-center justify-between">
        <h1 className="font-display text-2xl font-medium text-cream">Incidents</h1>
        <div className="flex gap-1 rounded-lg border border-ink-line p-0.5">
          {STATUS_FILTERS.map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={`rounded-md px-3 py-1 text-xs ${
                filter === s ? 'bg-amber/15 text-amber' : 'text-cream-dim hover:text-cream'
              }`}
            >
              {s.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-ember/30 bg-ember/10 px-4 py-2.5 text-sm text-ember">
          <AlertCircle size={15} />
          {error}
          <button onClick={refresh} className="ml-auto underline decoration-ember/40 underline-offset-2">
            Retry
          </button>
        </div>
      )}
      {loading && !error && (
        <div className="mt-6 flex items-center gap-2 text-sm text-cream-dim">
          <Loader2 size={15} className="animate-spin" /> Loading incidents
        </div>
      )}
      {!loading && !error && (
      <div className="mt-6 overflow-hidden rounded-xl border border-ink-line">
        <table className="w-full text-left text-sm">
          <thead className="bg-ink-raised text-xs uppercase tracking-wide text-cream-dim">
            <tr>
              <th className="px-4 py-3 font-normal">Incident</th>
              <th className="px-4 py-3 font-normal">Window</th>
              <th className="px-4 py-3 font-normal">Volume</th>
              <th className="px-4 py-3 font-normal">Risk score</th>
              <th className="px-4 py-3 font-normal">Severity</th>
              <th className="px-4 py-3 font-normal">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-line bg-ink">
            {incidents.map((i) => (
              <tr key={i.id} className="hover:bg-ink-raised">
                <td className="px-4 py-3">
                  <Link to={`/incidents/${i.id}`} className="font-mono text-xs text-amber underline decoration-amber/40 underline-offset-2 hover:decoration-amber">
                    {i.id}
                  </Link>
                </td>
                <td className="px-4 py-3 text-cream-dim">{new Date(i.window_start).toLocaleString()}</td>
                <td className="px-4 py-3 font-mono text-cream">
                  {i.observed_count} / {Math.round(i.expected_count)} ({i.count_ratio.toFixed(1)}x)
                </td>
                <td className="px-4 py-3 font-mono text-cream">{i.risk_score}/100</td>
                <td className="px-4 py-3"><SeverityBadge severity={i.severity} /></td>
                <td className="px-4 py-3"><StatusBadge status={i.status} /></td>
              </tr>
            ))}
            {incidents.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-cream-dim">
                  No incidents match this filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      )}
    </div>
  )
}

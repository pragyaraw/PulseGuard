import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  Activity,
  Clock,
  Loader2,
  MessageCircleQuestion,
  Play,
  ShieldAlert,
  SplitSquareVertical,
  Zap,
} from 'lucide-react'
import { api } from '../services/api'
import { KpiCard } from '../components/KpiCard'
import { PulseLine } from '../components/PulseLine'
import { useLiveEvents } from '../hooks/useLiveEvents'
import type { DashboardSummary, DetectionResult, Incident } from '../types/api'

const RANGE_OPTIONS = [
  { label: '1h', minutes: 60 },
  { label: '6h', minutes: 360 },
  { label: '24h', minutes: 1440 },
  { label: '7d', minutes: 10080 },
]

const VALUE_POINTS = [
  { icon: Activity, text: 'Detect unusual transaction bursts' },
  { icon: SplitSquareVertical, text: 'Separate fraud from legitimate demand' },
  { icon: MessageCircleQuestion, text: 'Explain why an incident was raised' },
]

function StatusItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-[11px] uppercase tracking-wide text-cream-dim">{label}</div>
      <div className="mt-0.5 text-sm text-cream">{value}</div>
    </div>
  )
}

export function Overview() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [results, setResults] = useState<DetectionResult[]>([])
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [rangeMinutes, setRangeMinutes] = useState(1440)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    const [s, r, i] = await Promise.all([
      api.dashboardSummary(),
      api.detectionResults(2000),
      api.incidents(),
    ])
    setSummary(s)
    setResults(r)
    setIncidents(i)
  }, [])

  useEffect(() => {
    refresh().catch((e) => setError(String(e)))
  }, [refresh])

  useLiveEvents(() => {
    refresh().catch(() => {})
  })

  const chartData = useMemo(() => {
    if (results.length === 0) return []
    const latest = new Date(results[results.length - 1].window_end).getTime()
    const cutoff = latest - rangeMinutes * 60_000
    return results
      .filter((r) => new Date(r.window_start).getTime() >= cutoff)
      .map((r) => ({
        t: new Date(r.window_start).getTime(),
        label: new Date(r.window_start).toLocaleString(undefined, {
          month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
        }),
        observed: r.observed_count,
        expected: Math.round(r.expected_count),
        flagged: r.is_fraud_spike,
      }))
  }, [results, rangeMinutes])

  const incidentMarkers = useMemo(() => {
    const byWindow = new Map(chartData.map((d) => [d.t, d]))
    return incidents
      .map((i) => {
        const t = new Date(i.window_start).getTime()
        const point = byWindow.get(t)
        return point ? { ...point, severity: i.severity } : null
      })
      .filter((x): x is NonNullable<typeof x> => x !== null)
  }, [incidents, chartData])

  const mostRecentIncident = incidents[0]
  const spikeAt = mostRecentIncident && chartData.length > 0 ? 0.82 : undefined

  async function runAction(name: string, fn: () => Promise<unknown>) {
    setBusy(name)
    setError(null)
    try {
      await fn()
      await refresh()
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(null)
    }
  }

  const engineStatus = error ? 'Needs attention' : summary ? 'Operational' : 'Starting up'
  const lastRun = summary?.last_detection_run_at
    ? new Date(summary.last_detection_run_at).toLocaleString(undefined, {
        month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
      })
    : 'Not run yet'

  return (
    <div className="mx-auto max-w-6xl px-8 py-10">
      {/* Hero */}
      <div className="rounded-2xl border border-ink-line bg-ink-raised px-8 py-10">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs uppercase tracking-[0.2em] text-amber">Fraud detection</div>
          <span className="rounded-full border border-ink-line px-2.5 py-0.5 text-xs text-cream-dim">
            Demo data
          </span>
        </div>
        <h1 className="mt-3 max-w-xl font-display text-4xl font-medium leading-tight text-cream">
          Know when transaction behavior stops looking normal.
        </h1>
        <p className="mt-3 max-w-lg text-sm text-cream-dim">
          PulseGuard learns {summary?.merchant_name ?? 'this merchant'}&apos;s normal transaction rhythm.
          Find unusual bursts without flagging normal demand spikes.
        </p>

        <div className="mt-5 flex flex-wrap gap-x-8 gap-y-2">
          {VALUE_POINTS.map(({ icon: Icon, text }) => (
            <div key={text} className="flex items-center gap-2 text-sm text-cream-dim">
              <Icon size={15} className="text-amber" />
              {text}
            </div>
          ))}
        </div>

        <div className="mt-6">
          <PulseLine width={720} height={140} spikeAt={spikeAt} />
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <button
            onClick={() => runAction('detect', api.runDetection)}
            disabled={busy !== null}
            className="inline-flex items-center gap-2 rounded-lg bg-amber px-4 py-2 text-sm font-medium text-ink hover:bg-amber/90 disabled:opacity-50"
          >
            {busy === 'detect' ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
            Run detection
          </button>
          <button
            onClick={() => runAction('fraud', api.simulateFraudBurst)}
            disabled={busy !== null}
            className="inline-flex items-center gap-2 rounded-lg border border-ember/40 bg-ember/10 px-4 py-2 text-sm font-medium text-ember hover:bg-ember/20 disabled:opacity-50"
          >
            {busy === 'fraud' ? <Loader2 size={16} className="animate-spin" /> : <ShieldAlert size={16} />}
            Simulate fraud burst
          </button>
          <button
            onClick={() => runAction('legit', api.simulateLegitimateSpike)}
            disabled={busy !== null}
            className="inline-flex items-center gap-2 rounded-lg border border-ink-line px-4 py-2 text-sm font-medium text-cream-dim hover:text-cream disabled:opacity-50"
          >
            {busy === 'legit' ? <Loader2 size={16} className="animate-spin" /> : <Zap size={16} />}
            Simulate legitimate spike
          </button>
        </div>
        {error && <div className="mt-4 text-sm text-ember">{error}</div>}

        {/* System status strip */}
        <div className="mt-8 grid grid-cols-2 gap-4 border-t border-ink-line pt-5 md:grid-cols-4">
          <div className="flex items-start gap-2">
            <span className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${error ? 'bg-ember' : 'bg-moss'}`} />
            <StatusItem label="Detection engine" value={engineStatus} />
          </div>
          <div className="flex items-start gap-2">
            <Clock size={13} className="mt-0.5 shrink-0 text-cream-dim" />
            <StatusItem label="Last detection run" value={lastRun} />
          </div>
          <StatusItem label="Detection method" value="Seasonal baseline plus value check" />
          <StatusItem label="Environment" value="Synthetic demo data" />
        </div>
      </div>

      {/* KPIs */}
      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <KpiCard label="Transactions monitored" value={(summary?.transactions_monitored ?? 0).toLocaleString()} />
        <KpiCard
          label="Active incidents"
          value={String(summary?.active_incidents ?? 0)}
          accent={summary && summary.active_incidents > 0 ? 'ember' : 'moss'}
        />
        <KpiCard
          label="Precision"
          value={summary?.precision != null ? `${(summary.precision * 100).toFixed(1)}%` : 'N/A'}
          accent="amber"
          hint="synthetic stress test"
        />
        <KpiCard
          label="False positive rate"
          value={summary?.false_positive_rate != null ? `${(summary.false_positive_rate * 100).toFixed(2)}%` : 'N/A'}
          accent="amber"
          hint="synthetic stress test"
        />
      </div>

      {/* Volume chart */}
      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="flex items-center justify-between">
          <div className="text-sm font-medium text-cream">Observed vs expected volume</div>
          <div className="flex gap-1 rounded-lg border border-ink-line p-0.5">
            {RANGE_OPTIONS.map((opt) => (
              <button
                key={opt.label}
                onClick={() => setRangeMinutes(opt.minutes)}
                className={`rounded-md px-2.5 py-1 text-xs ${
                  rangeMinutes === opt.minutes ? 'bg-amber/15 text-amber' : 'text-cream-dim hover:text-cream'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-4 h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData}>
              <CartesianGrid stroke="rgba(242,233,220,0.06)" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: '#9B9384', fontSize: 11 }} minTickGap={40} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: '#9B9384', fontSize: 11 }} axisLine={false} tickLine={false} width={36} />
              <Tooltip
                contentStyle={{ background: '#15130F', border: '1px solid rgba(242,233,220,0.12)', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#F2E9DC' }}
              />
              <Area type="monotone" dataKey="expected" stroke="none" fill="rgba(227,168,87,0.08)" />
              <Line type="monotone" dataKey="expected" stroke="#9B9384" strokeWidth={1.5} dot={false} strokeDasharray="4 3" name="Expected" />
              <Line type="monotone" dataKey="observed" stroke="#E3A857" strokeWidth={2} dot={false} name="Observed" />
              {incidentMarkers.map((m, i) => (
                <ReferenceDot
                  key={i}
                  x={m.label}
                  y={m.observed}
                  r={5}
                  fill={m.severity === 'CRITICAL' || m.severity === 'HIGH' ? '#C2542E' : '#E3A857'}
                  stroke="none"
                />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Recent incidents */}
      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="text-sm font-medium text-cream">Recent incidents</div>
        <div className="mt-3 divide-y divide-ink-line">
          {incidents.slice(0, 5).map((i) => (
            <div key={i.id} className="flex items-center justify-between py-2.5 text-sm">
              <div className="font-mono text-xs text-cream-dim">{i.id}</div>
              <div className="text-cream-dim">{new Date(i.window_start).toLocaleString()}</div>
              <div className="font-mono text-cream">{i.observed_count}/{Math.round(i.expected_count)}</div>
              <div className="text-cream-dim">{i.severity}</div>
            </div>
          ))}
          {incidents.length === 0 && <div className="py-4 text-sm text-cream-dim">No incidents yet.</div>}
        </div>
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Loader2 } from 'lucide-react'
import { api } from '../services/api'
import type { EvaluationResponse } from '../types/api'

function MetricTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-ink-line bg-ink px-4 py-3">
      <div className="text-xs uppercase tracking-wide text-cream-dim">{label}</div>
      <div className="mt-1 font-display text-2xl text-cream">{value}</div>
    </div>
  )
}

function pct(v: number | null | undefined) {
  return v == null ? '—' : `${(v * 100).toFixed(1)}%`
}

export function Evaluation() {
  const [data, setData] = useState<EvaluationResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.evaluation().then(setData).catch((e) => setError(String(e)))
  }, [])

  if (error) return <div className="px-8 py-10 text-ember">{error}</div>
  if (!data) {
    return (
      <div className="flex items-center gap-2 px-8 py-10 text-cream-dim">
        <Loader2 size={16} className="animate-spin" /> Running evaluation…
      </div>
    )
  }

  const m = data.synthetic_stress.metrics
  const prCurve = m.pr_curve ?? []

  return (
    <div className="mx-auto max-w-5xl px-8 py-10">
      <h1 className="font-display text-2xl font-medium text-cream">Evaluation</h1>
      <p className="mt-1 text-sm text-cream-dim">
        Strict chronological train &rarr; validation &rarr; test split. Every number below comes from
        the held-out test period &mdash; the model never sees it during fitting.
      </p>

      <div className="mt-2 inline-block rounded-full border border-amber/30 bg-amber/10 px-3 py-1 text-xs text-amber">
        {m.track}
      </div>

      <div className="mt-6 grid grid-cols-3 gap-3 md:grid-cols-6">
        <MetricTile label="Precision" value={pct(m.precision)} />
        <MetricTile label="Recall" value={pct(m.recall)} />
        <MetricTile label="F1" value={m.f1?.toFixed(3) ?? '—'} />
        <MetricTile label="PR-AUC" value={m.pr_auc?.toFixed(3) ?? '—'} />
        <MetricTile label="False-positive rate" value={pct(m.false_positive_rate)} />
        <MetricTile label="Latency" value={m.detection_latency_minutes != null ? `${m.detection_latency_minutes.toFixed(1)}m` : '—'} />
      </div>

      <div className="mt-3 text-xs text-cream-dim">
        {m.true_positives} true positives, {m.false_positives} false positives, {m.false_negatives} false negatives,
        out of {m.n_positive} injected events across {m.n_windows} windows.
      </div>

      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="text-sm font-medium text-cream">Precision-recall curve</div>
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={prCurve}>
              <CartesianGrid stroke="rgba(242,233,220,0.06)" />
              <XAxis
                dataKey="recall" type="number" domain={[0, 1]} tick={{ fill: '#9B9384', fontSize: 11 }}
                axisLine={false} tickLine={false} label={{ value: 'Recall', position: 'insideBottom', fill: '#9B9384', fontSize: 11, dy: 10 }}
              />
              <YAxis
                domain={[0, 1]} tick={{ fill: '#9B9384', fontSize: 11 }} axisLine={false} tickLine={false}
                label={{ value: 'Precision', angle: -90, position: 'insideLeft', fill: '#9B9384', fontSize: 11 }}
              />
              <Tooltip contentStyle={{ background: '#15130F', border: '1px solid rgba(242,233,220,0.12)', borderRadius: 8, fontSize: 12 }} />
              <Line type="monotone" dataKey="precision" stroke="#E3A857" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="text-sm font-medium text-cream">Ablation</div>
        <p className="mt-1 text-xs text-cream-dim">
          The naive threshold and seasonality-only rows are tested against the same windows &mdash; including
          legitimate demand spikes, which is exactly where they lose precision.
        </p>
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-cream-dim">
            <tr>
              <th className="py-2 font-normal">Model</th>
              <th className="py-2 font-normal">Precision</th>
              <th className="py-2 font-normal">Recall</th>
              <th className="py-2 font-normal">FPR</th>
              <th className="py-2 font-normal">Alerts</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-line">
            {data.synthetic_stress.ablation.map((row) => (
              <tr key={row.model}>
                <td className="py-2.5 pr-4 text-cream-dim">{row.model}</td>
                <td className="py-2.5 font-mono text-cream">{pct(row.precision)}</td>
                <td className="py-2.5 font-mono text-cream">{pct(row.recall)}</td>
                <td className="py-2.5 font-mono text-cream">{pct(row.false_positive_rate)}</td>
                <td className="py-2.5 font-mono text-cream">{row.alerts}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="text-sm font-medium text-cream">The cost of being wrong</div>
        <div className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-4">
          <MetricTile label="False positives" value={String(data.synthetic_stress.cost_of_being_wrong.false_positive_count)} />
          <MetricTile label="FP review cost" value={`₹${data.synthetic_stress.cost_of_being_wrong.total_false_positive_cost.toLocaleString()}`} />
          <MetricTile label="Missed bursts" value={String(data.synthetic_stress.cost_of_being_wrong.false_negative_count)} />
          <MetricTile label="FN exposure cost" value={`₹${data.synthetic_stress.cost_of_being_wrong.total_false_negative_cost.toLocaleString()}`} />
        </div>
        <p className="mt-3 text-xs text-cream-dim">
          Review cost and missed-burst exposure are configurable merchant inputs, not fixed constants &mdash;
          shown here at illustrative defaults.
        </p>
      </div>

      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="text-sm font-medium text-cream">Real-label evaluation (Kaggle Credit Card Fraud)</div>
        {'metrics' in data.real_label ? (
          <div className="mt-4 grid grid-cols-3 gap-3 md:grid-cols-5">
            <MetricTile label="Precision" value={pct(data.real_label.metrics.precision)} />
            <MetricTile label="Recall" value={pct(data.real_label.metrics.recall)} />
            <MetricTile label="F1" value={data.real_label.metrics.f1?.toFixed(3) ?? '—'} />
            <MetricTile label="FPR" value={pct(data.real_label.metrics.false_positive_rate)} />
            <MetricTile label="Windows" value={String(data.real_label.metrics.n_windows)} />
          </div>
        ) : (
          <p className="mt-2 text-sm text-cream-dim">{data.real_label.note}</p>
        )}
        {'caveat' in data.real_label && (
          <p className="mt-3 text-xs text-cream-dim">{data.real_label.caveat}</p>
        )}
      </div>
    </div>
  )
}

import { useCallback, useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowLeft, Check, Loader2, X } from 'lucide-react'
import { api } from '../services/api'
import { SeverityBadge, StatusBadge } from '../components/SeverityBadge'
import type { IncidentDetail } from '../types/api'

const STATUS_ACTIONS: { status: IncidentDetail['status']; label: string }[] = [
  { status: 'ACKNOWLEDGED', label: 'Acknowledge' },
  { status: 'RESOLVED', label: 'Resolve' },
  { status: 'FALSE_POSITIVE', label: 'Mark false positive' },
]

function EvidenceRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-b border-ink-line py-2.5 last:border-0">
      <span className="text-sm text-cream-dim">{label}</span>
      <span className="font-mono text-sm text-cream">{value}</span>
    </div>
  )
}

function GateRow({ label, passed }: { label: string; passed: boolean }) {
  return (
    <div className="flex items-center justify-between py-2">
      <span className="text-sm text-cream-dim">{label}</span>
      {passed ? (
        <span className="flex items-center gap-1 text-sm text-moss"><Check size={15} /> Passed</span>
      ) : (
        <span className="flex items-center gap-1 text-sm text-cream-dim"><X size={15} /> Not passed</span>
      )}
    </div>
  )
}

export function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [incident, setIncident] = useState<IncidentDetail | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [explanation, setExplanation] = useState<string | null>(null)
  const [explanationSource, setExplanationSource] = useState<string | null>(null)
  const [loadingExplanation, setLoadingExplanation] = useState(false)
  const [explanationError, setExplanationError] = useState<string | null>(null)
  const [updating, setUpdating] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    if (!id) return
    try {
      const detail = await api.incidentDetail(id)
      setIncident(detail)
      setLoadError(null)
      if (detail.explanation) {
        setExplanation(detail.explanation)
        setExplanationSource(detail.explanation_source)
      }
    } catch {
      setLoadError('Unable to load this incident. Check that the backend is running, then retry.')
    }
  }, [id])

  useEffect(() => {
    refresh()
  }, [refresh])

  async function loadExplanation() {
    if (!id) return
    setLoadingExplanation(true)
    setExplanationError(null)
    try {
      const resp = await api.incidentExplanation(id)
      setExplanation(resp.explanation)
      setExplanationSource(resp.source)
    } catch {
      setExplanationError('Unable to generate an explanation right now.')
    } finally {
      setLoadingExplanation(false)
    }
  }

  async function updateStatus(status: string) {
    if (!id) return
    setUpdating(status)
    setActionError(null)
    try {
      await api.updateIncidentStatus(id, status)
      await refresh()
    } catch {
      setActionError('That action did not go through. Check the backend and try again.')
    } finally {
      setUpdating(null)
    }
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-4xl px-8 py-10">
        <div className="flex items-center gap-2 rounded-lg border border-ember/30 bg-ember/10 px-4 py-2.5 text-sm text-ember">
          <AlertCircle size={15} />
          {loadError}
          <button onClick={refresh} className="ml-auto underline decoration-ember/40 underline-offset-2">
            Retry
          </button>
        </div>
      </div>
    )
  }

  if (!incident) {
    return (
      <div className="flex items-center gap-2 px-8 py-10 text-sm text-cream-dim">
        <Loader2 size={15} className="animate-spin" /> Loading
      </div>
    )
  }


  return (
    <div className="mx-auto max-w-4xl px-8 py-10">
      <button
        onClick={() => navigate('/incidents')}
        className="flex items-center gap-1.5 text-sm text-cream-dim hover:text-cream"
      >
        <ArrowLeft size={15} /> Back to incidents
      </button>

      <div className="mt-4 flex items-start justify-between">
        <div>
          <div className="flex items-center gap-3">
            <SeverityBadge severity={incident.severity} />
            <StatusBadge status={incident.status} />
          </div>
          <h1 className="mt-3 font-display text-2xl font-medium text-cream">
            Incident #{incident.id}
          </h1>
          <div className="mt-1 text-sm text-cream-dim">
            {incident.gates.count_anomaly && incident.gates.value_shift ? 'Fraud spike detected' : 'Under review'}
            {' · '}
            {new Date(incident.window_start).toLocaleString()} &ndash;{' '}
            {new Date(incident.window_end).toLocaleTimeString()}
          </div>
        </div>
        <div className="font-display text-4xl font-medium text-amber">{incident.risk_score}<span className="text-lg text-cream-dim">/100</span></div>
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-2">
        {STATUS_ACTIONS.filter((a) => a.status !== incident.status).map((a) => (
          <button
            key={a.status}
            onClick={() => updateStatus(a.status)}
            disabled={updating !== null}
            className="rounded-lg border border-ink-line px-3 py-1.5 text-sm text-cream-dim hover:border-amber/40 hover:text-amber disabled:opacity-50"
          >
            {updating === a.status ? <Loader2 size={14} className="inline animate-spin" /> : a.label}
          </button>
        ))}
        {actionError && (
          <span className="flex items-center gap-1.5 text-xs text-ember">
            <AlertCircle size={13} /> {actionError}
          </span>
        )}
      </div>

      <div className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
          <div className="text-sm font-medium text-cream">Evidence</div>
          <div className="mt-2">
            <EvidenceRow label="Observed volume" value={String(incident.observed_count)} />
            <EvidenceRow label="Expected volume" value={incident.expected_count.toFixed(1)} />
            <EvidenceRow label="Volume ratio" value={`${incident.count_ratio.toFixed(2)}x`} />
            <EvidenceRow label="Baseline median" value={`₹${incident.baseline_median.toLocaleString()}`} />
            <EvidenceRow label="Current median" value={`₹${incident.current_median.toLocaleString()}`} />
            <EvidenceRow label="KS statistic" value={incident.ks_statistic.toFixed(3)} />
            <EvidenceRow label="Tail probability" value={incident.tail_probability.toExponential(2)} />
          </div>
        </div>

        <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
          <div className="text-sm font-medium text-cream">Detection gates</div>
          <div className="mt-2">
            <GateRow label="Volume anomaly" passed={incident.gates.count_anomaly} />
            <GateRow label="Value shift" passed={incident.gates.value_shift} />
            <div className="mt-2 flex items-center justify-between border-t border-ink-line pt-3">
              <span className="text-sm font-medium text-cream">Final decision</span>
              <span className={`text-sm font-medium ${incident.gates.count_anomaly && incident.gates.value_shift ? 'text-ember' : 'text-moss'}`}>
                {incident.gates.count_anomaly && incident.gates.value_shift ? 'FRAUD SPIKE' : 'NO ALERT'}
              </span>
            </div>
          </div>

          <div className="mt-6 text-sm font-medium text-cream">Audit trail</div>
          <div className="mt-2 space-y-2">
            {incident.audit_trail.map((entry, idx) => (
              <div key={idx} className="flex justify-between text-xs">
                <span className="text-cream-dim">{entry.action}</span>
                <span className="font-mono text-cream-dim">{new Date(entry.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-6 rounded-xl border border-ink-line bg-ink-raised p-5">
        <div className="flex items-center justify-between">
          <div className="text-sm font-medium text-cream">Copilot explanation</div>
          {explanationSource && (
            <span className="rounded-full border border-ink-line px-2 py-0.5 text-xs text-cream-dim">
              {explanationSource === 'llm' ? 'LLM-phrased' : 'Deterministic'}
            </span>
          )}
        </div>
        {explanation ? (
          <p className="mt-3 text-sm leading-relaxed text-cream-dim">{explanation}</p>
        ) : (
          <button
            onClick={loadExplanation}
            disabled={loadingExplanation}
            className="mt-3 inline-flex items-center gap-2 rounded-lg bg-amber px-3 py-1.5 text-sm font-medium text-ink hover:bg-amber/90 disabled:opacity-50"
          >
            {loadingExplanation && <Loader2 size={14} className="animate-spin" />}
            Explain this incident
          </button>
        )}
        {explanationError && (
          <div className="mt-2 flex items-center gap-1.5 text-xs text-ember">
            <AlertCircle size={13} /> {explanationError}
          </div>
        )}
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Loader2, MessageSquareText, XCircle } from 'lucide-react'
import { api } from '../services/api'
import { SeverityBadge, StatusBadge } from '../components/SeverityBadge'
import type { IncidentDetail } from '../types/api'

type ActionKey = 'ACKNOWLEDGED' | 'RESOLVED' | 'FALSE_POSITIVE'

function nextStep(incident: IncidentDetail): string {
  if (incident.status === 'RESOLVED' || incident.status === 'FALSE_POSITIVE') {
    return 'No further action needed.'
  }
  if (incident.status === 'ACKNOWLEDGED') {
    return 'Resolve it or mark it as a false positive once you have reviewed the evidence.'
  }
  if (incident.severity === 'CRITICAL' || incident.severity === 'HIGH') {
    return 'Acknowledge this incident and review the evidence first.'
  }
  return 'Review when convenient. Both detection gates passed, but risk is lower than a critical alert.'
}

export function Copilot() {
  const [incidents, setIncidents] = useState<IncidentDetail[]>([])
  const [listLoading, setListLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<IncidentDetail | null>(null)
  const [explanation, setExplanation] = useState<string | null>(null)
  const [source, setSource] = useState<string | null>(null)
  const [showEvidence, setShowEvidence] = useState(false)
  const [loadingExplanation, setLoadingExplanation] = useState(false)
  const [explanationError, setExplanationError] = useState<string | null>(null)
  const [updating, setUpdating] = useState<ActionKey | null>(null)

  const loadIncidents = () => {
    setListLoading(true)
    setListError(null)
    api
      .incidents()
      .then(async (list) => {
        const details = await Promise.all(list.slice(0, 20).map((i) => api.incidentDetail(i.id)))
        setIncidents(details)
        if (details.length > 0) setSelectedId(details[0].id)
      })
      .catch(() => setListError('Unable to load incidents. Check that the backend is running, then retry.'))
      .finally(() => setListLoading(false))
  }

  useEffect(loadIncidents, [])

  useEffect(() => {
    if (!selectedId) return
    const found = incidents.find((i) => i.id === selectedId) ?? null
    setDetail(found)
    setExplanation(found?.explanation ?? null)
    setSource(found?.explanation_source ?? null)
    setShowEvidence(false)
  }, [selectedId, incidents])

  async function loadExplanation() {
    if (!selectedId) return
    setLoadingExplanation(true)
    setExplanationError(null)
    try {
      const resp = await api.incidentExplanation(selectedId)
      setExplanation(resp.explanation)
      setSource(resp.source)
    } catch {
      setExplanationError('Unable to generate an explanation right now.')
    } finally {
      setLoadingExplanation(false)
    }
  }

  async function updateStatus(status: ActionKey) {
    if (!selectedId) return
    setUpdating(status)
    try {
      await api.updateIncidentStatus(selectedId, status)
      const refreshed = await api.incidentDetail(selectedId)
      setIncidents((prev) => prev.map((i) => (i.id === selectedId ? refreshed : i)))
      setDetail(refreshed)
    } catch {
      setExplanationError('That action did not go through. Check the backend and try again.')
    } finally {
      setUpdating(null)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-8 py-10">
      <h1 className="flex items-center gap-2 font-display text-2xl font-medium text-cream">
        <MessageSquareText size={22} className="text-amber" /> Copilot
      </h1>
      <p className="mt-1 text-sm text-cream-dim">
        Pick an incident to see what the detector found and why. The copilot explains the result
        that is already there. It does not make a new fraud decision.
      </p>

      {listError && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-ember/30 bg-ember/10 px-4 py-2.5 text-sm text-ember">
          <AlertCircle size={15} />
          {listError}
          <button onClick={loadIncidents} className="ml-auto underline decoration-ember/40 underline-offset-2">
            Retry
          </button>
        </div>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 md:grid-cols-3">
        <div className="md:col-span-1 rounded-xl border border-ink-line bg-ink-raised">
          {listLoading && <div className="px-4 py-6 text-sm text-cream-dim">Loading incidents</div>}
          {incidents.map((i) => (
            <button
              key={i.id}
              onClick={() => setSelectedId(i.id)}
              className={`flex w-full flex-col gap-1 border-b border-ink-line px-4 py-3 text-left last:border-0 ${
                selectedId === i.id ? 'bg-amber/10' : 'hover:bg-ink'
              }`}
            >
              <span className="font-mono text-xs text-cream-dim">{i.id}</span>
              <div className="flex items-center justify-between">
                <span className="text-xs text-cream-dim">{new Date(i.window_start).toLocaleDateString()}</span>
                <SeverityBadge severity={i.severity} />
              </div>
            </button>
          ))}
          {!listLoading && incidents.length === 0 && (
            <div className="px-4 py-6 text-sm text-cream-dim">No incidents yet.</div>
          )}
        </div>

        <div className="md:col-span-2 space-y-4">
          {!detail && <div className="rounded-xl border border-ink-line bg-ink-raised p-5 text-sm text-cream-dim">Select an incident to see its details.</div>}

          {detail && (
            <>
              <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="font-mono text-sm text-cream">{detail.id}</div>
                    <div className="mt-1.5 flex items-center gap-2">
                      <SeverityBadge severity={detail.severity} />
                      <StatusBadge status={detail.status} />
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-display text-2xl text-amber">{detail.risk_score}</div>
                    <div className="text-xs text-cream-dim">risk score</div>
                  </div>
                </div>

                <div className="mt-4">
                  {loadingExplanation ? (
                    <div className="flex items-center gap-2 text-sm text-cream-dim">
                      <Loader2 size={15} className="animate-spin" /> Generating explanation
                    </div>
                  ) : explanation ? (
                    <p className="text-sm leading-relaxed text-cream-dim">{explanation}</p>
                  ) : (
                    <button
                      onClick={loadExplanation}
                      className="rounded-lg bg-amber px-3 py-1.5 text-sm font-medium text-ink hover:bg-amber/90"
                    >
                      Explain detection
                    </button>
                  )}
                  {explanationError && (
                    <div className="mt-2 flex items-center gap-1.5 text-xs text-ember">
                      <AlertCircle size={13} /> {explanationError}
                    </div>
                  )}
                </div>

                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-ink-line pt-4">
                  {explanation && (
                    <button
                      onClick={loadExplanation}
                      disabled={loadingExplanation}
                      className="rounded-lg border border-ink-line px-3 py-1.5 text-xs text-cream-dim hover:text-cream disabled:opacity-50"
                    >
                      Explain again
                    </button>
                  )}
                  <button
                    onClick={() => setShowEvidence((v) => !v)}
                    className="rounded-lg border border-ink-line px-3 py-1.5 text-xs text-cream-dim hover:text-cream"
                  >
                    {showEvidence ? 'Hide evidence' : 'Show evidence'}
                  </button>
                  {source && (
                    <span className="ml-auto rounded-full border border-ink-line px-2 py-0.5 text-xs text-cream-dim">
                      {source === 'llm' ? 'LLM phrased' : 'Deterministic'}
                    </span>
                  )}
                </div>
              </div>

              {showEvidence && (
                <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
                  <div className="text-sm font-medium text-cream">Key evidence</div>
                  <div className="mt-3 grid grid-cols-2 gap-3 text-sm md:grid-cols-3">
                    <div><span className="text-cream-dim">Observed </span><span className="font-mono text-cream">{detail.observed_count}</span></div>
                    <div><span className="text-cream-dim">Expected </span><span className="font-mono text-cream">{detail.expected_count.toFixed(1)}</span></div>
                    <div><span className="text-cream-dim">Ratio </span><span className="font-mono text-cream">{detail.count_ratio.toFixed(2)}x</span></div>
                    <div><span className="text-cream-dim">Baseline value </span><span className="font-mono text-cream">₹{detail.baseline_median.toLocaleString()}</span></div>
                    <div><span className="text-cream-dim">Current value </span><span className="font-mono text-cream">₹{detail.current_median.toLocaleString()}</span></div>
                    <div><span className="text-cream-dim">KS statistic </span><span className="font-mono text-cream">{detail.ks_statistic.toFixed(3)}</span></div>
                  </div>
                  <div className="mt-4 flex gap-4 border-t border-ink-line pt-3 text-sm">
                    <div className="flex items-center gap-1.5">
                      {detail.gates.count_anomaly ? <CheckCircle2 size={15} className="text-moss" /> : <XCircle size={15} className="text-cream-dim" />}
                      Volume anomaly
                    </div>
                    <div className="flex items-center gap-1.5">
                      {detail.gates.value_shift ? <CheckCircle2 size={15} className="text-moss" /> : <XCircle size={15} className="text-cream-dim" />}
                      Value shift
                    </div>
                  </div>
                </div>
              )}

              <div className="rounded-xl border border-ink-line bg-ink-raised p-5">
                <div className="text-sm font-medium text-cream">Recommended next step</div>
                <p className="mt-2 text-sm text-cream-dim">{nextStep(detail)}</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {detail.status !== 'ACKNOWLEDGED' && (
                    <button
                      onClick={() => updateStatus('ACKNOWLEDGED')}
                      disabled={updating !== null}
                      className="rounded-lg border border-ink-line px-3 py-1.5 text-sm text-cream-dim hover:border-amber/40 hover:text-amber disabled:opacity-50"
                    >
                      {updating === 'ACKNOWLEDGED' ? <Loader2 size={14} className="inline animate-spin" /> : 'Acknowledge'}
                    </button>
                  )}
                  {detail.status !== 'RESOLVED' && (
                    <button
                      onClick={() => updateStatus('RESOLVED')}
                      disabled={updating !== null}
                      className="rounded-lg border border-ink-line px-3 py-1.5 text-sm text-cream-dim hover:border-moss/40 hover:text-moss disabled:opacity-50"
                    >
                      {updating === 'RESOLVED' ? <Loader2 size={14} className="inline animate-spin" /> : 'Resolve'}
                    </button>
                  )}
                  {detail.status !== 'FALSE_POSITIVE' && (
                    <button
                      onClick={() => updateStatus('FALSE_POSITIVE')}
                      disabled={updating !== null}
                      className="rounded-lg border border-ink-line px-3 py-1.5 text-sm text-cream-dim hover:text-cream disabled:opacity-50"
                    >
                      {updating === 'FALSE_POSITIVE' ? <Loader2 size={14} className="inline animate-spin" /> : 'Mark false positive'}
                    </button>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

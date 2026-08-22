import { useEffect, useState } from 'react'
import { Loader2, MessageSquareText } from 'lucide-react'
import { api } from '../services/api'
import { SeverityBadge } from '../components/SeverityBadge'
import type { Incident } from '../types/api'

export function Copilot() {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [explanation, setExplanation] = useState<string | null>(null)
  const [source, setSource] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.incidents().then((list) => {
      setIncidents(list)
      if (list.length > 0) setSelectedId(list[0].id)
    })
  }, [])

  useEffect(() => {
    if (!selectedId) return
    setLoading(true)
    setExplanation(null)
    api
      .incidentExplanation(selectedId)
      .then((resp) => {
        setExplanation(resp.explanation)
        setSource(resp.source)
      })
      .finally(() => setLoading(false))
  }, [selectedId])

  const selected = incidents.find((i) => i.id === selectedId)

  return (
    <div className="mx-auto max-w-5xl px-8 py-10">
      <h1 className="flex items-center gap-2 font-display text-2xl font-medium text-cream">
        <MessageSquareText size={22} className="text-amber" /> Copilot
      </h1>
      <p className="mt-1 text-sm text-cream-dim">
        Pick an incident to get a plain-English explanation grounded in its computed evidence &mdash;
        the copilot only phrases what the statistical pipeline already found, it never re-decides fraud.
      </p>

      <div className="mt-6 grid grid-cols-3 gap-6">
        <div className="col-span-1 rounded-xl border border-ink-line bg-ink-raised">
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
          {incidents.length === 0 && <div className="px-4 py-6 text-sm text-cream-dim">No incidents yet.</div>}
        </div>

        <div className="col-span-2 rounded-xl border border-ink-line bg-ink-raised p-5">
          {!selected && <div className="text-sm text-cream-dim">Select an incident to see its explanation.</div>}
          {selected && (
            <>
              <div className="flex items-center justify-between">
                <div className="font-mono text-sm text-cream">{selected.id}</div>
                {source && (
                  <span className="rounded-full border border-ink-line px-2 py-0.5 text-xs text-cream-dim">
                    {source === 'llm' ? 'LLM-phrased' : 'Deterministic'}
                  </span>
                )}
              </div>
              <div className="mt-4">
                {loading ? (
                  <div className="flex items-center gap-2 text-sm text-cream-dim">
                    <Loader2 size={15} className="animate-spin" /> Generating explanation…
                  </div>
                ) : (
                  <p className="text-sm leading-relaxed text-cream-dim">{explanation}</p>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

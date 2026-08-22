interface KpiCardProps {
  label: string
  value: string
  hint?: string
  accent?: 'amber' | 'ember' | 'moss' | 'cream'
}

const ACCENTS: Record<string, string> = {
  amber: 'text-amber',
  ember: 'text-ember',
  moss: 'text-moss',
  cream: 'text-cream',
}

export function KpiCard({ label, value, hint, accent = 'cream' }: KpiCardProps) {
  return (
    <div className="rounded-xl border border-ink-line bg-ink-raised px-5 py-4">
      <div className="text-xs uppercase tracking-wider text-cream-dim">{label}</div>
      <div className={`mt-1.5 font-display text-3xl font-medium ${ACCENTS[accent]}`}>{value}</div>
      {hint && <div className="mt-1 text-xs text-cream-dim">{hint}</div>}
    </div>
  )
}

const STYLES: Record<string, string> = {
  LOW: 'bg-moss/15 text-moss border-moss/30',
  MEDIUM: 'bg-amber/15 text-amber border-amber/30',
  HIGH: 'bg-ember/20 text-ember border-ember/40',
  CRITICAL: 'bg-ember/30 text-ember border-ember/60',
}

export function SeverityBadge({ severity }: { severity: string }) {
  const style = STYLES[severity] ?? 'bg-cream-dim/15 text-cream-dim border-cream-dim/30'
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide font-mono ${style}`}
    >
      {severity}
    </span>
  )
}

const STATUS_STYLES: Record<string, string> = {
  NEW: 'bg-ember/20 text-ember border-ember/40',
  ACKNOWLEDGED: 'bg-amber/15 text-amber border-amber/30',
  RESOLVED: 'bg-moss/15 text-moss border-moss/30',
  FALSE_POSITIVE: 'bg-cream-dim/15 text-cream-dim border-cream-dim/30',
}

export function StatusBadge({ status }: { status: string }) {
  const style = STATUS_STYLES[status] ?? 'bg-cream-dim/15 text-cream-dim border-cream-dim/30'
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${style}`}>
      {status.replace('_', ' ')}
    </span>
  )
}

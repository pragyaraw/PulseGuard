interface PulseLineProps {
  width?: number
  height?: number
  spikeAt?: number // 0-1 fraction along the line where a sharp spike renders; omit for a calm line
  animated?: boolean
  strokeWidth?: number
  className?: string
}

function buildPath(w: number, h: number, spikeAt?: number): { path: string; spikeX: number; spikeY: number } {
  const mid = h / 2
  const amp = h * 0.16
  const points: [number, number][] = []
  const steps = 240
  const spikeIdx = spikeAt !== undefined ? Math.round(spikeAt * steps) : -1
  const spikeWidth = 10 // in steps, how sharp the spike is

  for (let i = 0; i <= steps; i++) {
    const x = (i / steps) * w
    let y = mid + Math.sin(i / 9) * amp * 0.35 + Math.sin(i / 23) * amp * 0.65
    if (spikeIdx >= 0 && Math.abs(i - spikeIdx) <= spikeWidth) {
      const dist = (i - spikeIdx) / spikeWidth // -1..1
      const falloff = Math.exp(-Math.pow(dist * 2.2, 2))
      y -= h * 0.62 * falloff
    }
    points.push([x, y])
  }

  const path = points
    .map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`)
    .join(' ')

  const spikePoint = spikeIdx >= 0 ? points[spikeIdx] : points[points.length - 1]
  return { path, spikeX: spikePoint[0], spikeY: spikePoint[1] }
}

export function PulseLine({
  width = 640,
  height = 160,
  spikeAt,
  animated = false,
  strokeWidth = 2.5,
  className = '',
}: PulseLineProps) {
  const { path, spikeX, spikeY } = buildPath(width, height, spikeAt)
  const hasSpike = spikeAt !== undefined

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width="100%"
      height={height}
      className={className}
      role="img"
      aria-label={hasSpike ? 'Transaction volume with a detected fraud spike' : 'Calm transaction volume baseline'}
    >
      <path
        d={path}
        fill="none"
        stroke={hasSpike ? '#C2542E' : '#E3A857'}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        opacity={0.9}
        {...(animated
          ? { strokeDasharray: 1000, className: 'animate-pulseTravel' }
          : {})}
      />
      {hasSpike && (
        <>
          <circle cx={spikeX} cy={spikeY} r={5} fill="#C2542E" />
          <circle cx={spikeX} cy={spikeY} r={10} fill="#C2542E" opacity={0.25} />
        </>
      )}
    </svg>
  )
}

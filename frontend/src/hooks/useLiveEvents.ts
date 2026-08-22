import { useEffect, useRef, useState } from 'react'
import { liveEventsUrl } from '../services/api'
import type { LiveEvent } from '../types/api'

export function useLiveEvents(onEvent?: (event: LiveEvent) => void) {
  const [connected, setConnected] = useState(false)
  const [lastEvent, setLastEvent] = useState<LiveEvent | null>(null)
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    let ws: WebSocket | null = null
    let retryTimer: ReturnType<typeof setTimeout> | null = null
    let cancelled = false

    function connect() {
      if (cancelled) return
      ws = new WebSocket(liveEventsUrl())
      ws.onopen = () => setConnected(true)
      ws.onclose = () => {
        setConnected(false)
        if (!cancelled) retryTimer = setTimeout(connect, 2000)
      }
      ws.onerror = () => ws?.close()
      ws.onmessage = (msg) => {
        try {
          const parsed: LiveEvent = JSON.parse(msg.data)
          setLastEvent(parsed)
          onEventRef.current?.(parsed)
        } catch {
          // ignore malformed frames
        }
      }
    }

    connect()
    return () => {
      cancelled = true
      if (retryTimer) clearTimeout(retryTimer)
      ws?.close()
    }
  }, [])

  return { connected, lastEvent }
}

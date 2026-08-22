import type {
  DashboardSummary,
  DetectionResult,
  EvaluationResponse,
  Incident,
  IncidentDetail,
  SimulationResponse,
  Transaction,
} from '../types/api'

const BASE = '/api'
const DEFAULT_MERCHANT = 'acme-commerce'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const body = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${body}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  merchantId: DEFAULT_MERCHANT,

  dashboardSummary: () => request<DashboardSummary>(`/dashboard/summary?merchant_id=${DEFAULT_MERCHANT}`),

  transactions: (limit = 300) =>
    request<Transaction[]>(`/transactions?merchant_id=${DEFAULT_MERCHANT}&limit=${limit}`),

  detectionResults: (limit = 500) =>
    request<DetectionResult[]>(`/detection-results?merchant_id=${DEFAULT_MERCHANT}&limit=${limit}`),

  incidents: (status?: string) =>
    request<Incident[]>(
      `/incidents?merchant_id=${DEFAULT_MERCHANT}${status ? `&status=${status}` : ''}`,
    ),

  incidentDetail: (id: string) => request<IncidentDetail>(`/incidents/${id}`),

  updateIncidentStatus: (id: string, status: string) =>
    request<Incident>(`/incidents/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),

  incidentExplanation: (id: string) =>
    request<{ incident_id: string; explanation: string; source: string }>(
      `/incidents/${id}/explanation`,
    ),

  runDetection: () =>
    request<{ windows_scored: number; new_incidents: number }>(
      `/detection/run?merchant_id=${DEFAULT_MERCHANT}`,
      { method: 'POST' },
    ),

  simulateLegitimateSpike: () =>
    request<SimulationResponse>(`/simulation/legitimate-spike?merchant_id=${DEFAULT_MERCHANT}`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),

  simulateFraudBurst: () =>
    request<SimulationResponse>(`/simulation/fraud-spike?merchant_id=${DEFAULT_MERCHANT}`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),

  startAmbientTraffic: () =>
    request<{ transactions_generated: number }>(
      `/simulation/start?merchant_id=${DEFAULT_MERCHANT}`,
      { method: 'POST' },
    ),

  evaluation: () => request<EvaluationResponse>(`/evaluation?merchant_id=${DEFAULT_MERCHANT}`),
}

export function liveEventsUrl(): string {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}/ws/live?merchant_id=${DEFAULT_MERCHANT}`
}

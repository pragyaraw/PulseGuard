export interface Transaction {
  id: string
  timestamp: string
  amount: number
  event_type: string
}

export interface DetectionResult {
  window_start: string
  window_end: string
  expected_count: number
  observed_count: number
  count_ratio: number
  tail_probability: number
  ks_statistic: number
  ks_p_value: number
  baseline_median: number
  current_median: number
  count_anomaly: boolean
  value_shift: boolean
  is_fraud_spike: boolean
  risk_score: number
  severity: string
  model_family: string
}

export interface Gates {
  count_anomaly: boolean
  value_shift: boolean
}

export interface Incident {
  id: string
  merchant_id: string
  window_start: string
  window_end: string
  risk_score: number
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
  observed_count: number
  expected_count: number
  count_ratio: number
  tail_probability: number
  ks_statistic: number
  baseline_median: number
  current_median: number
  status: 'NEW' | 'ACKNOWLEDGED' | 'RESOLVED' | 'FALSE_POSITIVE'
  explanation: string | null
  explanation_source: string | null
  created_at: string
  updated_at: string
}

export interface AuditLogEntry {
  action: string
  created_at: string
}

export interface IncidentDetail extends Incident {
  gates: Gates
  audit_trail: AuditLogEntry[]
}

export interface DashboardSummary {
  merchant_id: string
  merchant_name: string
  transactions_monitored: number
  active_incidents: number
  precision: number | null
  false_positive_rate: number | null
  last_detection_run_at: string | null
  current_window_count: number
}

export interface SimulationResponse {
  event_type: string
  start: string
  end: string
  rate_multiplier: number
  transactions_generated: number
}

export interface EvaluationMetrics {
  track: string
  n_windows: number
  n_positive: number
  precision: number | null
  recall: number | null
  f1: number | null
  pr_auc: number | null
  false_positive_rate: number | null
  alert_count: number
  true_positives: number
  false_positives: number
  false_negatives: number
  detection_latency_minutes: number | null
  pr_curve?: { precision: number; recall: number }[]
}

export interface AblationRow {
  model: string
  precision: number | null
  recall: number | null
  false_positive_rate: number | null
  alerts: number
}

export interface CostOfBeingWrong {
  false_positive_count: number
  review_cost_per_alert: number
  total_false_positive_cost: number
  false_negative_count: number
  estimated_loss_per_missed_burst: number
  total_false_negative_cost: number
  total_cost_of_errors: number
  true_positives_caught: number
}

export interface EvaluationResponse {
  synthetic_stress: {
    fit_diagnostics: Record<string, unknown>
    split: Record<string, unknown>
    metrics: EvaluationMetrics
    ablation: AblationRow[]
    cost_of_being_wrong: CostOfBeingWrong
  }
  real_label:
    | {
        metrics: EvaluationMetrics
        ablation: AblationRow[]
        caveat: string
      }
    | { available: false; note: string }
}

export interface LiveEvent {
  type: 'incident_created' | 'incident_updated' | 'detection_run_complete' | 'simulation_started'
  payload: Record<string, unknown>
}

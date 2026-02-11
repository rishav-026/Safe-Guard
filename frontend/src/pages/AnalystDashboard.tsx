import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api/client'
import MetricCard from '../components/MetricCard'

interface AdminMetrics {
  validation_metrics?: { accuracy: number; roc_auc: number }
  test_metrics?: { accuracy: number; roc_auc: number }
  confusion_matrix?: number[][]
  recent_transactions: {
    user_id: string
    amount: number
    timestamp: string
    decision: string
    risk_score: number
    location_region: string
    behavior_risk_score?: number
  }[]
}

interface VoiceCallSummary {
  call_id: string
  timestamp: string
  voice_risk_score: number
  is_scam_call: boolean
  deepfake_risk_score: number
  transcript: string
  scam_type: string
}

const AnalystDashboard = () => {
  const [metrics, setMetrics] = useState<AdminMetrics | null>(null)
  const [calls, setCalls] = useState<VoiceCallSummary[]>([])

  useEffect(() => {
    const fetchMetrics = async () => {
      const response = await api.get<AdminMetrics>('/admin/metrics')
      setMetrics(response.data)
    }
    fetchMetrics().catch(() => setMetrics(null))
  }, [])

  useEffect(() => {
    const fetchCalls = async () => {
      const response = await api.get<VoiceCallSummary[]>('/voice/recent-calls')
      setCalls(response.data)
    }
    fetchCalls().catch(() => setCalls([]))
  }, [])

  const confusion = metrics?.confusion_matrix || [[0, 0], [0, 0]]
  const [tn, fp] = confusion[0]
  const [fn, tp] = confusion[1]

  const barData = [
    { name: 'TP', value: tp },
    { name: 'FP', value: fp },
    { name: 'FN', value: fn },
    { name: 'TN', value: tn }
  ]

  const pieData = [
    { name: 'Fraud Detected', value: tp },
    { name: 'Missed Fraud', value: fn }
  ]

  return (
    <div className="dashboard">
      <section className="metrics-grid">
        <MetricCard label="Validation AUC" value={metrics?.validation_metrics?.roc_auc?.toFixed(3) || '—'} tone="good" />
        <MetricCard label="Validation Accuracy" value={metrics?.validation_metrics?.accuracy?.toFixed(3) || '—'} />
        <MetricCard label="Test AUC" value={metrics?.test_metrics?.roc_auc?.toFixed(3) || '—'} tone="good" />
        <MetricCard label="Test Accuracy" value={metrics?.test_metrics?.accuracy?.toFixed(3) || '—'} />
      </section>

      <section className="chart-grid">
        <div className="card">
          <h3>Detection Outcomes</h3>
          <div className="chart-wrapper">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={barData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" fill="#7e9bff" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>Fraud Coverage</h3>
          <div className="chart-wrapper">
            <ResponsiveContainer width="100%" height={240}>
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={60} outerRadius={90}>
                  {pieData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={index === 0 ? '#ff5c5c' : '#5e6672'} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      <section className="card table-card">
        <h3>Recent Transactions</h3>
        <div className="table">
          <div className="table-row header txn-grid">
            <span>User</span>
            <span>Amount</span>
            <span>Region</span>
            <span>Decision</span>
            <span>Risk</span>
            <span>Behavior</span>
            <span>Timestamp</span>
          </div>
          {metrics?.recent_transactions?.slice(0, 8).map((txn, idx) => (
            <div className="table-row txn-grid" key={`${txn.user_id}-${idx}`}>
              <span>{txn.user_id}</span>
              <span>₹{txn.amount.toFixed(0)}</span>
              <span>{txn.location_region}</span>
              <span className={`pill ${txn.decision.toLowerCase()}`}>{txn.decision}</span>
              <span>{txn.risk_score.toFixed(1)}</span>
              <span>{txn.behavior_risk_score !== undefined ? txn.behavior_risk_score.toFixed(0) : '—'}</span>
              <span>{new Date(txn.timestamp).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="card table-card">
        <h3>Call Intelligence (VoiceShield)</h3>
        <div className="table">
          <div className="table-row header call-grid">
            <span>Call ID</span>
            <span>Risk</span>
            <span>Deepfake</span>
            <span>Scam</span>
            <span>Type</span>
            <span>Timestamp</span>
          </div>
          {calls.slice(0, 6).map(call => (
            <div className="table-row call-grid" key={call.call_id}>
              <span>{call.call_id.slice(0, 8)}...</span>
              <span>{call.voice_risk_score.toFixed(0)}</span>
              <span>{call.deepfake_risk_score.toFixed(0)}</span>
              <span className={`pill ${call.is_scam_call ? 'block' : 'safe'}`}>
                {call.is_scam_call ? 'SCAM' : 'OK'}
              </span>
              <span>{call.scam_type}</span>
              <span>{new Date(call.timestamp).toLocaleString()}</span>
            </div>
          ))}
        </div>
        {calls[0] && (
          <div className="call-detail">
            <p className="muted">Latest call transcript:</p>
            <p>{calls[0].transcript}</p>
          </div>
        )}
      </section>
    </div>
  )
}

export default AnalystDashboard

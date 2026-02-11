import React, { useEffect, useRef, useState } from 'react'
import RiskGauge from '../components/RiskGauge'
import ExplanationChips from '../components/ExplanationChips'
import { api } from '../api/client'
import { BehaviorSDK } from '../behavior/sdk'

interface ScoreResponse {
  transaction_id: string
  risk_score: number
  decision: string
  user_explanation: string
  analyst_explanations: { feature: string; impact: string }[]
  rule_hits: { rule_id: string; description: string; boost: number }[]
  recommended_action: string
  cool_off_seconds: number
  refund_grace_seconds: number
  refund_expires_at?: string | null
  interrupt_message?: string | null
  voice_risk_score?: number | null
  is_scam_call?: boolean | null
  deepfake_risk_score?: number | null
  call_id?: string | null
  behavior_risk_score?: number | null
  behavior_feature_contributions?: Record<string, number> | null
}

const createSessionId = () =>
  (typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `sess-${Date.now()}`)

const initialForm = {
  user_id: 'u00042',
  amount: 1200,
  currency: 'INR',
  merchant_category: 'UPI_P2P',
  timestamp: new Date().toISOString(),
  device_id: 'dev_u00042_0',
  location_region: 'BLR',
  recipient_upi: 'priya@upi',
  note: 'Dinner split',
  phone_activity_recent: false,
  phone_activity_type: 'none',
  screen_sharing_detected: false,
  recent_call_duration_sec: 0,
  sms_keyword_flag: 'none',
  call_in_progress: false,
  session_id: createSessionId(),
  recent_call_id: undefined as string | undefined,
  voice_risk_score: undefined as number | undefined,
  is_scam_call: undefined as boolean | undefined,
  deepfake_risk_score: undefined as number | undefined
}

const scenarios = {
  safe: {
    user_id: 'u00042',
    amount: 950,
    currency: 'INR',
    merchant_category: 'UPI_P2P',
    timestamp: '2025-11-20T11:15:00Z',
    device_id: 'dev_u00042_0',
    location_region: 'BLR',
    recipient_upi: 'priya@upi',
    note: 'Lunch split',
    phone_activity_recent: false,
    phone_activity_type: 'none',
    screen_sharing_detected: false,
    recent_call_duration_sec: 0,
    sms_keyword_flag: 'none',
    call_in_progress: false,
    voice_risk_score: 8,
    is_scam_call: false,
    deepfake_risk_score: 5
  },
  kyc: {
    user_id: 'u00042',
    amount: 50000,
    currency: 'INR',
    merchant_category: 'UPI_P2P',
    timestamp: '2025-11-20T02:47:00Z',
    device_id: 'dev_u00042_2',
    location_region: 'DEL',
    recipient_upi: 'fraudster@upi',
    note: 'Urgent verification',
    phone_activity_recent: true,
    phone_activity_type: 'kyc_call',
    screen_sharing_detected: true,
    recent_call_duration_sec: 320,
    sms_keyword_flag: 'kyc',
    call_in_progress: true,
    voice_risk_score: 92,
    is_scam_call: true,
    deepfake_risk_score: 48
  },
  caution: {
    user_id: 'u00042',
    amount: 3000,
    currency: 'INR',
    merchant_category: 'UPI_MERCHANT',
    timestamp: '2025-11-20T18:20:00Z',
    device_id: 'dev_u00042_0',
    location_region: 'BLR',
    recipient_upi: 'shop@upi',
    note: 'Grocery',
    phone_activity_recent: false,
    phone_activity_type: 'none',
    screen_sharing_detected: false,
    recent_call_duration_sec: 0,
    sms_keyword_flag: 'none',
    call_in_progress: false,
    voice_risk_score: 0,
    is_scam_call: false,
    deepfake_risk_score: 0
  }
}

const UserTransactionPage = () => {
  const [form, setForm] = useState(initialForm)
  const [result, setResult] = useState<ScoreResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [otp, setOtp] = useState('')
  const [stepUpMessage, setStepUpMessage] = useState('')
  const [cancelMessage, setCancelMessage] = useState('')
  const [liveMode, setLiveMode] = useState(false)
  const [liveStatus, setLiveStatus] = useState('Idle')
  const [cooldownLeft, setCooldownLeft] = useState(0)
  const [refundLeft, setRefundLeft] = useState(0)
  const [showInterrupt, setShowInterrupt] = useState(false)
  const [callFile, setCallFile] = useState<File | null>(null)
  const [callAnalysis, setCallAnalysis] = useState<any | null>(null)
  const [callMessage, setCallMessage] = useState('')
  const formRef = useRef(form)
  const wsRef = useRef<WebSocket | null>(null)
  const callDurationRef = useRef(0)
  const behaviorRef = useRef<BehaviorSDK | null>(null)

  const updateField = (field: string, value: string | number | boolean) => {
    setForm(prev => ({ ...prev, [field]: value }))
  }

  const handleKeyDown = (field: string) => (event: React.KeyboardEvent<HTMLInputElement>) => {
    behaviorRef.current?.handleKeyDown(field, event.key)
  }

  const handleKeyUp = (field: string) => (event: React.KeyboardEvent<HTMLInputElement>) => {
    behaviorRef.current?.handleKeyUp(field, event.key)
  }

  const trackEdit = (field: string) => {
    behaviorRef.current?.trackFieldEdit(field)
  }

  useEffect(() => {
    formRef.current = form
  }, [form])

  useEffect(() => {
    if (!form.session_id) return
    if (behaviorRef.current) {
      behaviorRef.current.stop()
    }
    const sdk = new BehaviorSDK(form.session_id, form.user_id)
    sdk.start()
    behaviorRef.current = sdk
    return () => sdk.stop()
  }, [form.session_id])

  useEffect(() => {
    behaviorRef.current?.setUserId(form.user_id)
  }, [form.user_id])

  useEffect(() => {
    if (!result) return
    setCooldownLeft(result.cool_off_seconds)
    setRefundLeft(result.refund_grace_seconds)
    if (result.decision === 'CAUTION' || result.decision === 'BLOCK') {
      setShowInterrupt(true)
    }
  }, [result])

  useEffect(() => {
    if (!showInterrupt || cooldownLeft <= 0) return
    const timer = window.setInterval(() => {
      setCooldownLeft(prev => (prev > 0 ? prev - 1 : 0))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [showInterrupt, cooldownLeft])

  useEffect(() => {
    if (refundLeft <= 0) return
    const timer = window.setInterval(() => {
      setRefundLeft(prev => (prev > 0 ? prev - 1 : 0))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [refundLeft])

  useEffect(() => {
    if (!liveMode) {
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
      setLiveStatus('Idle')
      return
    }

    const baseUrl = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace('http', 'ws')
    const ws = new WebSocket(`${baseUrl}/ws/risk-stream`)
    wsRef.current = ws
    setLiveStatus('Connecting...')

    ws.onopen = () => {
      setLiveStatus('Live')
      callDurationRef.current = formRef.current.recent_call_duration_sec || 0
    }

    ws.onmessage = event => {
      const data = JSON.parse(event.data)
      setResult(data)
    }

    ws.onerror = () => setLiveStatus('Error')
    ws.onclose = () => setLiveStatus('Disconnected')

    const interval = window.setInterval(() => {
      if (ws.readyState !== WebSocket.OPEN) return
      const current = formRef.current
      if (current.call_in_progress) {
        callDurationRef.current += 1
      } else {
        callDurationRef.current = 0
      }
      const tx = {
        ...current,
        timestamp: new Date().toISOString(),
        recent_call_duration_sec: callDurationRef.current
      }
      ws.send(JSON.stringify({ transaction: tx }))
    }, 1000)

    return () => {
      window.clearInterval(interval)
      ws.close()
    }
  }, [liveMode])

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    setCancelMessage('')
    try {
      behaviorRef.current?.markSubmit()
      await behaviorRef.current?.flushNow()
      const response = await api.post<ScoreResponse>('/score-transaction', form)
      setResult(response.data)
    } catch (err) {
      setError('Failed to score transaction. Check the backend server.')
    } finally {
      setLoading(false)
    }
  }

  const verifyStepUp = async () => {
    setStepUpMessage('')
    try {
      const response = await api.post<{ approved: boolean; message: string }>('/step-up/verify', {
        user_id: form.user_id,
        otp
      })
      setStepUpMessage(response.data.message)
    } catch {
      setStepUpMessage('Step-up verification failed. Try again.')
    }
  }

  const analyzeCall = async () => {
    if (!callFile) {
      setCallMessage('Please choose an audio file first.')
      return
    }
    setCallMessage('Analyzing call...')
    try {
      const formData = new FormData()
      formData.append('audio_file', callFile)
      const response = await api.post('/voice/analyze-call', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      setCallAnalysis(response.data)
      setCallMessage('Call analyzed successfully.')
      updateField('recent_call_id', response.data.call_id)
      updateField('voice_risk_score', response.data.voice_risk_score)
      updateField('is_scam_call', response.data.is_scam_call)
      updateField('deepfake_risk_score', response.data.deepfake_risk_score)
    } catch {
      setCallMessage('Call analysis failed.')
    }
  }

  const cancelTransaction = async () => {
    if (!result?.transaction_id) return
    try {
      const response = await api.post<{ cancelled: boolean; message: string }>('/transaction/cancel', {
        transaction_id: result.transaction_id
      })
      setCancelMessage(response.data.message)
      if (response.data.cancelled) {
        setRefundLeft(0)
      }
    } catch {
      setCancelMessage('Unable to cancel at the moment.')
    }
  }

  const behaviorSignals = result?.behavior_feature_contributions
    ? Object.entries(result.behavior_feature_contributions)
        .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .slice(0, 2)
    : []

  const applyScenario = (scenario: typeof scenarios.safe) => {
    const sessionId = createSessionId()
    setForm({ ...scenario, session_id: sessionId })
  }

  return (
    <div className="page-grid">
      <section className="card">
        <h2>Simulate Transaction</h2>
        <p className="muted">GuardianShield evaluates risk before the transaction is executed.</p>
        <div className="scenario-buttons">
          <button type="button" onClick={() => applyScenario(scenarios.safe)}>Normal SAFE</button>
          <button type="button" onClick={() => applyScenario(scenarios.kyc)}>KYC Scam BLOCK</button>
          <button type="button" onClick={() => applyScenario(scenarios.caution)}>Borderline CAUTION</button>
        </div>
        <div className="live-row">
          <label className="toggle">
            <input
              type="checkbox"
              checked={liveMode}
              onChange={e => setLiveMode(e.target.checked)}
            />
            <span>Live Call Context</span>
          </label>
          <span className={`live-status ${liveMode ? 'on' : 'off'}`}>{liveStatus}</span>
        </div>
        <div className="call-row">
          <label className="call-label">Analyze Recent Call (VoiceShield)</label>
          <input
            type="file"
            accept="audio/*"
            onChange={e => setCallFile(e.target.files?.[0] || null)}
          />
          <button type="button" onClick={analyzeCall}>
            Analyze Call
          </button>
          {callMessage && <p className="muted">{callMessage}</p>}
          {callAnalysis && (
            <div className="call-summary">
              <div>
                <strong>Voice Risk:</strong> {callAnalysis.voice_risk_score}
              </div>
              <div>
                <strong>Scam Type:</strong> {callAnalysis.scam_type}
              </div>
              <div>
                <strong>Transcript:</strong> {callAnalysis.transcript}
              </div>
            </div>
          )}
        </div>
        <form onSubmit={submit} className="form-grid">
          <label>
            User ID
            <input
              value={form.user_id}
              onChange={e => updateField('user_id', e.target.value)}
              onKeyDown={handleKeyDown('user_id')}
              onKeyUp={handleKeyUp('user_id')}
              onBlur={() => trackEdit('user_id')}
            />
          </label>
          <label>
            Session ID
            <input value={form.session_id || ''} readOnly />
          </label>
          <label>
            Amount
            <input
              type="number"
              value={form.amount}
              onChange={e => {
                updateField('amount', Number(e.target.value))
                trackEdit('amount')
              }}
              onKeyDown={handleKeyDown('amount')}
              onKeyUp={handleKeyUp('amount')}
            />
          </label>
          <label>
            Recipient UPI
            <input
              value={form.recipient_upi}
              onChange={e => {
                updateField('recipient_upi', e.target.value)
                trackEdit('recipient_upi')
              }}
              onKeyDown={handleKeyDown('recipient_upi')}
              onKeyUp={handleKeyUp('recipient_upi')}
            />
          </label>
          <label>
            Note
            <input
              value={form.note}
              onChange={e => {
                updateField('note', e.target.value)
                trackEdit('note')
              }}
              onKeyDown={handleKeyDown('note')}
              onKeyUp={handleKeyUp('note')}
            />
          </label>
          <label>
            Merchant Category
            <select
              value={form.merchant_category}
              onChange={e => updateField('merchant_category', e.target.value)}
            >
              <option>UPI_P2P</option>
              <option>UPI_MERCHANT</option>
              <option>BILL_PAY</option>
              <option>WALLET_TOPUP</option>
              <option>ECOM</option>
            </select>
          </label>
          <label>
            Timestamp
            <input
              type="datetime-local"
              value={form.timestamp.slice(0, 16)}
              onChange={e => updateField('timestamp', new Date(e.target.value).toISOString())}
            />
          </label>
          <label>
            Device ID
            <input
              value={form.device_id}
              onChange={e => {
                updateField('device_id', e.target.value)
                trackEdit('device_id')
              }}
              onKeyDown={handleKeyDown('device_id')}
              onKeyUp={handleKeyUp('device_id')}
            />
          </label>
          <label>
            Location Region
            <select
              value={form.location_region}
              onChange={e => updateField('location_region', e.target.value)}
            >
              <option>BLR</option>
              <option>MUM</option>
              <option>DEL</option>
              <option>HYD</option>
              <option>CHE</option>
              <option>PUN</option>
              <option>KOL</option>
              <option>AMD</option>
            </select>
          </label>
          <label>
            Call In Progress
            <select
              value={form.call_in_progress ? 'yes' : 'no'}
              onChange={e => updateField('call_in_progress', e.target.value === 'yes')}
            >
              <option value="no">No</option>
              <option value="yes">Yes</option>
            </select>
          </label>
          <label>
            Phone Activity
            <select
              value={form.phone_activity_type}
              onChange={e => {
                updateField('phone_activity_type', e.target.value)
                updateField('phone_activity_recent', e.target.value !== 'none')
              }}
            >
              <option value="none">None</option>
              <option value="otp_request">OTP Request</option>
              <option value="kyc_call">KYC Call</option>
              <option value="unknown_call">Unknown Call</option>
            </select>
          </label>
          <label>
            SMS Keyword
            <select
              value={form.sms_keyword_flag}
              onChange={e => updateField('sms_keyword_flag', e.target.value)}
            >
              <option value="none">None</option>
              <option value="kyc">KYC</option>
              <option value="otp">OTP</option>
              <option value="bank">Bank Alert</option>
              <option value="upi">UPI</option>
              <option value="loan">Loan</option>
            </select>
          </label>
          <label>
            Screen Sharing Detected
            <select
              value={form.screen_sharing_detected ? 'yes' : 'no'}
              onChange={e => updateField('screen_sharing_detected', e.target.value === 'yes')}
            >
              <option value="no">No</option>
              <option value="yes">Yes</option>
            </select>
          </label>
          <label>
            Call Duration (sec)
            <input
              type="number"
              value={form.recent_call_duration_sec}
              onChange={e => updateField('recent_call_duration_sec', Number(e.target.value))}
              disabled={form.call_in_progress && liveMode}
            />
          </label>
          <button type="submit" disabled={loading || liveMode}>
            {liveMode ? 'Live mode active' : loading ? 'Scoring...' : 'Score Transaction'}
          </button>
        </form>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="card highlight">
        <h2>Risk Assessment</h2>
        <p className="muted">Decision returned in under 200ms with contextual reasoning.</p>
        {result ? (
          <>
            {(result.behavior_risk_score || 0) >= 70 && (
              <div className="behavior-banner">
                Behavioral biometrics warning: unusual typing or navigation patterns detected.
              </div>
            )}
            {(result.voice_risk_score || 0) >= 70 && (
              <div className="voice-banner">
                VoiceShield warning: High-risk call detected before this transaction.
              </div>
            )}
            <RiskGauge score={result.risk_score} decision={result.decision} />
            <p className="explanation">{result.user_explanation}</p>
            <ExplanationChips items={result.analyst_explanations} />
            <div className="action-row">
              <span className="action-label">Recommended Action</span>
              <span className={`action-pill ${result.recommended_action.toLowerCase()}`}>
                {result.recommended_action}
              </span>
              {result.cool_off_seconds > 0 && (
                <span className="cooloff">Cool-off: {cooldownLeft}s</span>
              )}
            </div>
            {result.voice_risk_score !== undefined && (
              <div className="voice-metrics">
                <span>Voice Risk: {Math.round(result.voice_risk_score || 0)}</span>
                <span>Deepfake Risk: {Math.round(result.deepfake_risk_score || 0)}</span>
                <span>{result.is_scam_call ? 'Scam Call: Yes' : 'Scam Call: No'}</span>
              </div>
            )}
            {result.behavior_risk_score !== undefined && (
              <div className="behavior-metrics">
                <span>Behavior Risk: {Math.round(result.behavior_risk_score || 0)}</span>
                {behaviorSignals.map(([feature, value]) => (
                  <span key={feature}>
                    {feature.replace(/_/g, ' ')} {Math.round(value)} pts
                  </span>
                ))}
              </div>
            )}
            {result.interrupt_message && <p className="interrupt-text">{result.interrupt_message}</p>}
            {refundLeft > 0 && (
              <div className="refund-row">
                <span className="refund-label">Refund grace window</span>
                <span className="refund-timer">{refundLeft}s remaining</span>
                <button type="button" onClick={cancelTransaction} className="refund-btn">
                  Cancel Transaction
                </button>
                {cancelMessage && <span className="muted">{cancelMessage}</span>}
              </div>
            )}
            {result.rule_hits.length > 0 && (
              <div className="rules">
                <h4>Triggered Rules</h4>
                {result.rule_hits.map(hit => (
                  <div key={hit.rule_id} className="rule-item">
                    <span>{hit.description}</span>
                    <span className="boost">+{hit.boost}</span>
                  </div>
                ))}
              </div>
            )}
            {result.recommended_action === 'STEP_UP' && (
              <div className="step-up">
                <label>
                  Enter OTP
                  <input value={otp} onChange={e => setOtp(e.target.value)} />
                </label>
                <button type="button" onClick={verifyStepUp}>
                  Verify OTP
                </button>
                {stepUpMessage && <p className="muted">{stepUpMessage}</p>}
              </div>
            )}
          </>
        ) : (
          <div className="placeholder">
            <p>Run a scenario to see the risk score and explanation.</p>
          </div>
        )}
      </section>
      {showInterrupt && result && (
        <div className="interrupt-overlay">
          <div className="interrupt-card">
            <h3>Scam Interruption</h3>
            <p>{result.interrupt_message || 'High-risk transaction detected.'}</p>
            {cooldownLeft > 0 ? (
              <p className="muted">Forced pause: {cooldownLeft}s</p>
            ) : (
              <p className="muted">Pause complete. Verify or cancel before proceeding.</p>
            )}
            <div className="interrupt-actions">
              <button type="button" onClick={() => setShowInterrupt(false)}>
                I Understand
              </button>
              <button
                type="button"
                className="ghost"
                onClick={() => window.alert('Calling bank support...')}
              >
                Call Bank
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default UserTransactionPage

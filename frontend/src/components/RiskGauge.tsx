import React from 'react'

interface RiskGaugeProps {
  score: number
  decision: string
}

const RiskGauge: React.FC<RiskGaugeProps> = ({ score, decision }) => {
  const clamped = Math.max(0, Math.min(100, score))
  const angle = -180 + (clamped / 100) * 180
  const color = decision === 'SAFE' ? '#2fc98f' : decision === 'CAUTION' ? '#f4b740' : '#ff5c5c'

  return (
    <div className="gauge">
      <svg viewBox="0 0 200 120">
        <defs>
          <linearGradient id="gaugeGradient" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#2fc98f" />
            <stop offset="55%" stopColor="#f4b740" />
            <stop offset="100%" stopColor="#ff5c5c" />
          </linearGradient>
        </defs>
        <path
          d="M20 100 A80 80 0 0 1 180 100"
          fill="none"
          stroke="url(#gaugeGradient)"
          strokeWidth="14"
          strokeLinecap="round"
        />
        <g transform={`translate(100 100) rotate(${angle})`}>
          <line x1="0" y1="0" x2="70" y2="0" stroke={color} strokeWidth="5" />
          <circle cx="0" cy="0" r="7" fill={color} />
        </g>
      </svg>
      <div className="gauge-meta">
        <span className="gauge-score">{Math.round(clamped)}</span>
        <span className={`gauge-decision ${decision.toLowerCase()}`}>{decision}</span>
      </div>
    </div>
  )
}

export default RiskGauge

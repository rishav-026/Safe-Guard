import React from 'react'

interface MetricCardProps {
  label: string
  value: string | number
  tone?: 'good' | 'warn' | 'bad'
}

const MetricCard: React.FC<MetricCardProps> = ({ label, value, tone }) => {
  return (
    <div className={`metric-card ${tone || ''}`}>
      <p>{label}</p>
      <h3>{value}</h3>
    </div>
  )
}

export default MetricCard

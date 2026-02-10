import React from 'react'

interface ExplanationChipProps {
  items: { feature: string; impact: string }[]
}

const ExplanationChips: React.FC<ExplanationChipProps> = ({ items }) => {
  return (
    <div className="chips">
      {items.map((item, idx) => (
        <span key={`${item.feature}-${idx}`} className={`chip ${item.impact}`}>
          {item.feature.replace(/_/g, ' ')}
        </span>
      ))}
    </div>
  )
}

export default ExplanationChips

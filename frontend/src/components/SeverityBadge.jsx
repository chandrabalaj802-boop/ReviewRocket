import React from 'react';

export default function SeverityBadge({ severity }) {
  const isHigh = String(severity).toLowerCase() === 'high';
  return (
    <span className={`badge ${isHigh ? 'badge-high' : 'badge-medium'}`}>
      <span aria-hidden="true">{isHigh ? '🔴' : '🟡'}</span>
      {isHigh ? 'High' : 'Medium'}
    </span>
  );
}

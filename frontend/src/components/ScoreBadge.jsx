import React from 'react';

export default function ScoreBadge({ score }) {
  const num = Number(score ?? 0);
  const variant = num >= 85 ? 'good' : num >= 60 ? 'mid' : 'low';
  return <span className={`badge badge-score-${variant}`}>{num} / 100</span>;
}

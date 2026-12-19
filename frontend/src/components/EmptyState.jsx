import React from 'react';

export default function EmptyState({ title, description, action = null }) {
  return (
    <div className="state-panel">
      <h3>{title}</h3>
      <p style={{ maxWidth: 460, margin: '0 auto 1.25rem' }}>{description}</p>
      {action}
    </div>
  );
}

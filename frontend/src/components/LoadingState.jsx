import React from 'react';

export default function LoadingState({ message = 'Loading…' }) {
  return (
    <div className="state-panel" role="status">
      <div className="spinner" aria-hidden="true" />
      <p style={{ margin: 0 }}>{message}</p>
    </div>
  );
}

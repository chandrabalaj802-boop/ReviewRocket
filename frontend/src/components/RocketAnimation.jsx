import React from 'react';

export default function RocketAnimation({ launching = false }) {
  return (
    <div className={`rocket-stage ${launching ? 'launching' : ''}`} aria-hidden="true">
      <svg className="rocket-path" viewBox="0 0 100 100" preserveAspectRatio="none">
        <path d="M4 96 96 4" />
      </svg>
      <div className={`rocket-actor ${launching ? 'launching' : ''}`}>
        <svg className="rocket-image" viewBox="0 0 100 120">
          <path d="M50 5C35 22 29 40 29 67h42C71 40 65 22 50 5Z" />
          <path d="M29 52 12 75l17-4M71 52l17 23-17-4M40 68v16l10-7 10 7V68" />
          <circle cx="50" cy="43" r="7" />
          <path d="M41 84 50 111l9-27" />
        </svg>
      </div>
    </div>
  );
}

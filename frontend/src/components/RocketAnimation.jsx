import React, { useState } from 'react';

/**
 * Displays the user's exact attached rocket image (/assets/rocket.png) at bottom-left,
 * tilted toward top-right. When `launching` is true, flies diagonally to top-right
 * over ~1.5s with ease-in easing, slight scale-up, and a soft glow trail.
 */
export default function RocketAnimation({ launching = false }) {
  const [missingAsset, setMissingAsset] = useState(false);

  return (
    <div className="rocket-stage" aria-hidden="true">
      <div className={`rocket-actor ${launching ? 'launching' : ''}`}>
        <div className="rocket-glow-trail" />
        {!missingAsset ? (
          <img
            src="/assets/rocket.png"
            alt=""
            className="rocket-image"
            draggable={false}
            onError={() => setMissingAsset(true)}
          />
        ) : (
          <div className="rocket-placeholder">
            <strong style={{ fontFamily: 'var(--font-display)', fontStyle: 'italic' }}>
              rocket.png
            </strong>
            <span>Save your exact image to /public/assets/rocket.png</span>
          </div>
        )}
      </div>
    </div>
  );
}

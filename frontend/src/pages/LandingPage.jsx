import React from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

const FEATURES = [
  {
    index: '01',
    title: 'Zero-Noise Diff Reviews',
    body: 'Skips lock files, binaries, and minified bundles automatically. Respects your severity threshold and per-file cap so reviewers see real bugs, never clutter.',
  },
  {
    index: '02',
    title: 'Language-Aware Intelligence',
    body: 'Dedicated prompts for Python, Java, C, and JavaScript/React catch memory leaks, hooks misuse, null risks, security flaws, and leftover console logs.',
  },
  {
    index: '03',
    title: 'One Crisp PR Summary',
    body: 'Posts a single score (0–100), Top 3 prioritized fixes, and file-grouped findings directly on GitHub—while tracking quality trends on your dashboard.',
  },
];

export default function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="landing-shell">
      <nav className="landing-nav">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem' }}>
          <div className="brand-mark">R</div>
          <span className="brand-name" style={{ fontSize: '1.45rem' }}>
            ReviewRocket
          </span>
        </div>
        <Link to={user ? '/dashboard' : '/login'} className="btn btn-pink btn-sm">
          {user ? 'Open Dashboard' : 'Login with GitHub'}
        </Link>
      </nav>

      <section className="hero-section">
        <div>
          <div className="page-eyebrow">Automated AI Code Review Bot</div>
          <h1 className="hero-title">
            Review every pull request <span>in seconds</span>
          </h1>
          <p className="hero-copy">
            Connect any GitHub repository and let Google Gemini inspect every diff file by file—delivering a clear 0–100 score, Top 3 fixes, and high-signal feedback before your team hits merge.
          </p>
          <div className="hero-actions">
            <Link to={user ? '/dashboard' : '/login'} className="btn btn-pink btn-lg">
              {user ? 'Go to Dashboard' : 'Login with GitHub'}
            </Link>
            <a href="#features" className="btn btn-outline btn-lg">
              Explore Features
            </a>
          </div>
        </div>

        <aside className="hero-stat-panel" aria-label="How scoring works">
          <div
            style={{
              textTransform: 'uppercase',
              letterSpacing: '0.14em',
              fontSize: '0.72rem',
              fontWeight: 600,
              marginBottom: '0.35rem',
            }}
          >
            Core Metrics Model
          </div>
          <h3>Scorecard Logic</h3>
          <div className="hero-stat-row">
            <span>Starting baseline</span>
            <span className="hero-stat-num">100</span>
          </div>
          <div className="hero-stat-row">
            <span>🔴 High-severity finding</span>
            <span className="hero-stat-num">−15</span>
          </div>
          <div className="hero-stat-row">
            <span>🟡 Medium-severity finding</span>
            <span className="hero-stat-num">−5</span>
          </div>
          <div className="hero-stat-row">
            <span>Monthly cost</span>
            <span className="hero-stat-num">$0</span>
          </div>
        </aside>
      </section>

      <section id="features" style={{ paddingTop: '1.5rem' }}>
        <div className="page-eyebrow">Built for Signal Over Noise</div>
        <h2 style={{ fontSize: 'clamp(1.8rem, 3vw, 2.3rem)', marginBottom: '1.35rem' }}>
          Why teams ship faster with ReviewRocket
        </h2>
        <div className="features-grid">
          {FEATURES.map((feat) => (
            <article key={feat.index} className="feature-card">
              <div className="feature-index">{feat.index}</div>
              <h3>{feat.title}</h3>
              <p>{feat.body}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

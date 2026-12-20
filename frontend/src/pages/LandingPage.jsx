import React from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

const FEATURES = [
  {
    title: 'Zero noise',
    body: 'Only real bugs.',
  },
  {
    title: 'Any language',
    body: 'Python, Java, C, JavaScript.',
  },
  {
    title: 'One score',
    body: '0 to 100 on every PR.',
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
      </nav>

      <section className="hero-section">
        <div>
          <h1 className="hero-title">
            Review every PR <span>in seconds.</span>
          </h1>
          <p className="hero-copy">AI code reviews on every pull request.</p>
          <div className="hero-actions">
            <Link to={user ? '/dashboard' : '/login'} className="btn btn-pink btn-lg">
              Login with GitHub
            </Link>
          </div>
        </div>

        <aside className="hero-stat-panel" aria-label="How scoring works">
          <div className="hero-stat-row">
            <span>Baseline</span>
            <span className="hero-stat-num">100</span>
          </div>
          <div className="hero-stat-row">
            <span>High issue</span>
            <span className="hero-stat-num">-15</span>
          </div>
          <div className="hero-stat-row">
            <span>Medium issue</span>
            <span className="hero-stat-num">-5</span>
          </div>
        </aside>
      </section>

      <section id="features" style={{ paddingTop: '1.5rem' }}>
        <div className="features-grid">
          {FEATURES.map((feature) => (
            <article key={feature.title} className="feature-card">
              <h3>{feature.title}</h3>
              <p>{feature.body}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import LoadingState from '../components/LoadingState';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const LANGUAGE_CHOICES = [
  { key: 'python', label: 'Python' },
  { key: 'java', label: 'Java' },
  { key: 'c', label: 'C / C++' },
  { key: 'javascript', label: 'JavaScript / React / TS' },
  { key: 'other', label: 'Other Languages (fallback)' },
];

export default function SettingsPage() {
  const [threshold, setThreshold] = useState('high+medium');
  const [maxIssues, setMaxIssues] = useState(5);
  const [languages, setLanguages] = useState(['python', 'java', 'c', 'javascript', 'other']);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await api.getSettings();
        if (!active) return;
        setThreshold(data.severity_threshold || 'high+medium');
        setMaxIssues(Number(data.max_issues_per_file ?? 5));
        setLanguages(data.enabled_languages || ['python', 'java', 'c', 'javascript', 'other']);
      } catch (err) {
        if (active) showToast(err.message || 'Failed to load settings.', 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [showToast]);

  const toggleLanguage = (key) => {
    setLanguages((prev) => {
      if (prev.includes(key)) {
        if (prev.length === 1) {
          showToast('Keep at least one language enabled.', 'error');
          return prev;
        }
        return prev.filter((l) => l !== key);
      }
      return [...prev, key];
    });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        severity_threshold: threshold,
        max_issues_per_file: Number(maxIssues),
        enabled_languages: languages,
      });
      setThreshold(updated.severity_threshold);
      setMaxIssues(updated.max_issues_per_file);
      setLanguages(updated.enabled_languages);
      showToast('Review preferences saved.', 'success');
    } catch (err) {
      showToast(err.message || 'Failed to save settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleLogout = async () => {
    try {
      await logout();
      showToast('Signed out of ReviewRocket.', 'success');
      navigate('/');
    } catch (err) {
      showToast(err.message || 'Failed to sign out.', 'error');
    }
  };

  return (
    <div>
      <header className="page-header">
        <div>
          <div className="page-eyebrow">Preferences</div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">
            Control review noise, severity sensitivity, and language coverage for future pull requests.
          </p>
        </div>
      </header>

      {loading ? (
        <LoadingState message="Loading your preferences…" />
      ) : (
        <div className="settings-stack">
          <form onSubmit={handleSave} className="card-outlined">
            <div>
              <div className="page-eyebrow">Noise Control</div>
              <h2 style={{ fontSize: '1.45rem' }}>Severity Threshold</h2>
              <p style={{ color: 'var(--white-muted)', margin: '0.35rem 0 0.75rem', fontSize: '0.94rem' }}>
                Choose whether ReviewRocket reports only critical high-severity issues or both high and medium findings.
              </p>
              <div className="radio-group">
                <button
                  type="button"
                  className={`option-chip ${threshold === 'high' ? 'selected' : ''}`}
                  onClick={() => setThreshold('high')}
                >
                  🔴 High only
                </button>
                <button
                  type="button"
                  className={`option-chip ${threshold === 'high+medium' ? 'selected' : ''}`}
                  onClick={() => setThreshold('high+medium')}
                >
                  🔴 + 🟡 High &amp; Medium
                </button>
              </div>
            </div>

            <hr className="section-rule" />

            <div>
              <div className="page-eyebrow">Per-File Cap</div>
              <h2 style={{ fontSize: '1.45rem' }}>Max Issues per File</h2>
              <p style={{ color: 'var(--white-muted)', margin: '0.35rem 0 0.75rem', fontSize: '0.94rem' }}>
                Prevent comment flooding on large diffs (default: 5). High-severity findings are always prioritized.
              </p>
              <input
                type="number"
                min={1}
                max={20}
                className="text-input"
                style={{ width: 120 }}
                value={maxIssues}
                onChange={(e) => setMaxIssues(e.target.value)}
              />
            </div>

            <hr className="section-rule" />

            <div>
              <div className="page-eyebrow">Language Coverage</div>
              <h2 style={{ fontSize: '1.45rem' }}>Enabled Languages</h2>
              <p style={{ color: 'var(--white-muted)', margin: '0.35rem 0 0.75rem', fontSize: '0.94rem' }}>
                Select which language categories ReviewRocket should analyze when a PR arrives.
              </p>
              <div className="lang-check-grid">
                {LANGUAGE_CHOICES.map((lang) => {
                  const selected = languages.includes(lang.key);
                  return (
                    <button
                      key={lang.key}
                      type="button"
                      className={`option-chip ${selected ? 'selected' : ''}`}
                      onClick={() => toggleLanguage(lang.key)}
                    >
                      {selected ? '✓ ' : ''}
                      {lang.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div style={{ marginTop: '1.8rem' }}>
              <button type="submit" className="btn btn-pink" disabled={saving}>
                {saving ? 'Saving…' : 'Save Preferences'}
              </button>
            </div>
          </form>

          <section className="card-pink" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
            <div>
              <h2 style={{ fontSize: '1.45rem', color: 'var(--maroon)' }}>Account Session</h2>
              <p style={{ margin: '0.25rem 0 0', fontSize: '0.94rem' }}>
                Signed in as <strong>@{user?.username}</strong> via GitHub OAuth.
              </p>
            </div>
            <button type="button" className="btn btn-maroon" onClick={handleLogout}>
              Log Out
            </button>
          </section>
        </div>
      )}
    </div>
  );
}

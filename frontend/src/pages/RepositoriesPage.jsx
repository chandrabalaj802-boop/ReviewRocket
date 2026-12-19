import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingState from '../components/LoadingState';
import { useToast } from '../context/ToastContext';

export default function RepositoriesPage() {
  const [repos, setRepos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [search, setSearch] = useState('');
  const { showToast } = useToast();

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await api.getRepos();
        if (active) setRepos(data.repos || []);
      } catch (err) {
        if (active) showToast(err.message || 'Failed to load repositories.', 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [showToast]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return repos;
    return repos.filter(
      (r) =>
        r.full_name.toLowerCase().includes(q) ||
        (r.description || '').toLowerCase().includes(q) ||
        (r.language || '').toLowerCase().includes(q)
    );
  }, [repos, search]);

  const handleToggle = async (repo) => {
    setBusyId(repo.id);
    try {
      if (repo.reviews_enabled) {
        await api.disableRepo(repo.id);
        setRepos((prev) =>
          prev.map((r) =>
            r.id === repo.id ? { ...r, reviews_enabled: false, webhook_id: null } : r
          )
        );
        showToast(`Disabled reviews for ${repo.full_name}.`, 'success');
      } else {
        const res = await api.enableRepo(repo.id);
        setRepos((prev) =>
          prev.map((r) =>
            r.id === repo.id
              ? { ...r, reviews_enabled: true, webhook_id: res.webhook_id }
              : r
          )
        );
        showToast(`Enabled PR reviews & webhook for ${repo.full_name}.`, 'success');
      }
    } catch (err) {
      showToast(err.message || 'Could not update repository webhook.', 'error');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <header className="page-header">
        <div>
          <div className="page-eyebrow">Webhooks</div>
          <h1 className="page-title">Repositories</h1>
          <p className="page-subtitle">
            Toggle automated pull request reviews per repository. Enabling registers a signed GitHub webhook.
          </p>
        </div>
        <div className="field">
          <label htmlFor="repo-search">Search</label>
          <input
            id="repo-search"
            type="text"
            className="text-input"
            placeholder="Filter repositories…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </header>

      {loading ? (
        <LoadingState message="Fetching your GitHub repositories…" />
      ) : !filtered.length ? (
        <EmptyState
          title="No matching repositories"
          description={
            search
              ? 'Try clearing your search term to see all repositories.'
              : 'No GitHub repositories were returned for your account.'
          }
        />
      ) : (
        <div className="repo-list">
          {filtered.map((repo) => {
            const isBusy = busyId === repo.id;
            return (
              <article
                key={repo.id}
                className={`repo-card ${repo.reviews_enabled ? 'enabled' : ''}`}
              >
                <div>
                  <div className="repo-title-row">
                    <h2 className="repo-name">{repo.full_name}</h2>
                    {repo.is_private && (
                      <span className="badge badge-lang">Private</span>
                    )}
                  </div>
                  <p className="repo-desc">
                    {repo.description || 'No description provided.'}
                  </p>
                </div>

                <div className="repo-footer">
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {repo.language && (
                      <span className="badge badge-lang">{repo.language}</span>
                    )}
                    <span className="badge badge-lang">
                      {repo.default_branch}
                    </span>
                  </div>

                  <label className="toggle-wrap">
                    <span style={{ fontSize: '0.88rem', color: 'var(--pink-light)' }}>
                      {isBusy
                        ? 'Updating…'
                        : repo.reviews_enabled
                          ? 'Reviews enabled'
                          : 'Enable reviews'}
                    </span>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={repo.reviews_enabled}
                      aria-label={`Enable reviews for ${repo.full_name}`}
                      className={`toggle-btn ${repo.reviews_enabled ? 'on' : ''}`}
                      disabled={isBusy}
                      onClick={() => handleToggle(repo)}
                    >
                      <span className="toggle-knob" />
                    </button>
                  </label>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}

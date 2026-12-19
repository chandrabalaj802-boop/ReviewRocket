import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingState from '../components/LoadingState';
import ScoreBadge from '../components/ScoreBadge';
import { useToast } from '../context/ToastContext';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function ReviewsPage() {
  const [reviews, setReviews] = useState([]);
  const [filterOptions, setFilterOptions] = useState({ repos: [], languages: [] });
  const [repoFilter, setRepoFilter] = useState('');
  const [langFilter, setLangFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();
  const { showToast } = useToast();

  useEffect(() => {
    let active = true;
    setLoading(true);
    (async () => {
      try {
        const data = await api.getReviews({
          repo: repoFilter,
          language: langFilter,
          severity: severityFilter,
        });
        if (!active) return;
        setReviews(data.reviews || []);
        setFilterOptions(data.filters || { repos: [], languages: [] });
      } catch (err) {
        if (active) showToast(err.message || 'Failed to load reviews.', 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [repoFilter, langFilter, severityFilter, showToast]);

  const clearFilters = () => {
    setRepoFilter('');
    setLangFilter('');
    setSeverityFilter('');
  };

  return (
    <div>
      <header className="page-header">
        <div>
          <div className="page-eyebrow">History</div>
          <h1 className="page-title">All Reviews</h1>
          <p className="page-subtitle">
            Browse every automated pull request review and filter by repository, language, or severity.
          </p>
        </div>
      </header>

      <div className="filter-bar">
        <div className="field">
          <label htmlFor="filter-repo">Repository</label>
          <select
            id="filter-repo"
            className="select-input"
            value={repoFilter}
            onChange={(e) => setRepoFilter(e.target.value)}
          >
            <option value="">All repositories</option>
            {filterOptions.repos.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="filter-lang">Language</label>
          <select
            id="filter-lang"
            className="select-input"
            value={langFilter}
            onChange={(e) => setLangFilter(e.target.value)}
          >
            <option value="">All languages</option>
            {filterOptions.languages.map((lang) => (
              <option key={lang} value={lang}>
                {lang}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="filter-sev">Severity</label>
          <select
            id="filter-sev"
            className="select-input"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
          >
            <option value="">Any severity</option>
            <option value="high">Has High issues</option>
            <option value="medium">Has Medium issues</option>
          </select>
        </div>

        {(repoFilter || langFilter || severityFilter) && (
          <button type="button" className="btn btn-outline btn-sm" onClick={clearFilters}>
            Clear Filters
          </button>
        )}
      </div>

      {loading ? (
        <LoadingState message="Loading review history…" />
      ) : !reviews.length ? (
        <EmptyState
          title="No reviews found"
          description={
            repoFilter || langFilter || severityFilter
              ? 'No pull request reviews match your current filter selection.'
              : 'Connect a repository and open a pull request to generate your first ReviewRocket report.'
          }
          action={
            repoFilter || langFilter || severityFilter ? (
              <button type="button" className="btn btn-pink btn-sm" onClick={clearFilters}>
                Reset Filters
              </button>
            ) : (
              <Link to="/repositories" className="btn btn-pink btn-sm">
                Connect Repositories
              </Link>
            )
          }
        />
      ) : (
        <div className="card-outlined">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Repo</th>
                  <th>PR Title</th>
                  <th>Language</th>
                  <th>Score</th>
                  <th>Issues</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {reviews.map((rev) => (
                  <tr
                    key={rev.id}
                    className="clickable-row"
                    onClick={() => navigate(`/reviews/${rev.id}`)}
                  >
                    <td style={{ color: 'var(--pink-light)' }}>{rev.repo_name}</td>
                    <td>
                      <strong>#{rev.pr_number}</strong> {rev.title}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                        {rev.languages?.length ? (
                          rev.languages.map((lang) => (
                            <span key={lang} className="badge badge-lang">
                              {lang}
                            </span>
                          ))
                        ) : (
                          <span style={{ color: 'var(--white-muted)' }}>—</span>
                        )}
                      </div>
                    </td>
                    <td>
                      <ScoreBadge score={rev.score} />
                    </td>
                    <td>
                      <strong>{rev.issue_count}</strong>{' '}
                      <span style={{ color: 'var(--white-muted)', fontSize: '0.84rem' }}>
                        (🔴 {rev.high_count} · 🟡 {rev.medium_count})
                      </span>
                    </td>
                    <td style={{ color: 'var(--white-muted)' }}>
                      {formatDate(rev.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingState from '../components/LoadingState';
import ScoreBadge from '../components/ScoreBadge';
import ScoreTrendChart from '../components/ScoreTrendChart';
import { useToast } from '../context/ToastContext';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();
  const { showToast } = useToast();

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await api.getStats();
        if (active) setStats(data);
      } catch (err) {
        if (active) showToast(err.message || 'Failed to load dashboard stats.', 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [showToast]);

  return (
    <div>
      <header className="page-header">
        <div>
          <h1 className="page-title">Dashboard</h1>
        </div>
        <Link to="/repositories" className="btn btn-pink btn-sm">
          Connect repo
        </Link>
      </header>

      {loading ? (
        <LoadingState message="Loading your Core Metrics…" />
      ) : (
        <>
          <section className="metrics-grid" aria-label="Core metrics">
            <article className="metric-card">
              <div className="metric-label">PRs reviewed</div>
              <div className="metric-value">{stats?.total_prs_reviewed ?? 0}</div>
            </article>

            <article className="metric-card">
              <div className="metric-label">Average score</div>
              <div className="metric-value">
                {stats?.total_prs_reviewed ? `${stats.average_score}` : '—'}
              </div>
            </article>

            <article className="metric-card">
              <div className="metric-label">High issues</div>
              <div className="metric-value metric-value-danger">
                {stats?.high_severity_issues ?? 0}
              </div>
            </article>

            <article className="metric-card">
              <div className="metric-label">Repos</div>
              <div className="metric-value">{stats?.repos_connected ?? 0}</div>
            </article>
          </section>

          <section className="card-outlined" style={{ marginBottom: '1.8rem' }}>
            <div className="chart-header">
              <div>
                <h2 style={{ fontSize: '1.55rem' }}>Score over time</h2>
              </div>
            </div>
            {stats?.score_trend?.length ? (
              <ScoreTrendChart data={stats.score_trend} />
            ) : (
              <p className="dashboard-empty">No reviews yet.</p>
            )}
          </section>

          <section className="card-outlined">
            <div className="chart-header">
              <div>
                <h2 style={{ fontSize: '1.55rem' }}>Recent reviews</h2>
              </div>
              <Link to="/reviews" className="btn btn-outline btn-sm">
                View all
              </Link>
            </div>

            {!stats?.recent_reviews?.length ? (
              <EmptyState
                title="No reviews yet."
                description="Enable reviews on a repo, then open a pull request."
                action={
                  <Link to="/repositories" className="btn btn-outline btn-sm">
                    Go to Repositories
                  </Link>
                }
              />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Repository</th>
                      <th>Pull Request</th>
                      <th>Score</th>
                      <th>Issues</th>
                      <th>Date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.recent_reviews.map((rev) => (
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
                          <ScoreBadge score={rev.score} />
                        </td>
                        <td>
                          {rev.high_count > 0 && (
                            <span style={{ marginRight: '0.6rem' }}>🔴 {rev.high_count}</span>
                          )}
                          <span>🟡 {rev.medium_count}</span>
                        </td>
                        <td style={{ color: 'var(--white-muted)' }}>
                          {formatDate(rev.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

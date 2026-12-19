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
          <div className="page-eyebrow">Core Metrics</div>
          <h1 className="page-title">Review Dashboard</h1>
          <p className="page-subtitle">
            Automated pull request health across your connected GitHub repositories.
          </p>
        </div>
        <Link to="/repositories" className="btn btn-pink btn-sm">
          Connect Repository
        </Link>
      </header>

      {loading ? (
        <LoadingState message="Loading your Core Metrics…" />
      ) : (
        <>
          <section className="metrics-grid" aria-label="Core metrics">
            <article className="metric-card">
              <div className="metric-label">Total PRs Reviewed</div>
              <div className="metric-value">{stats?.total_prs_reviewed ?? 0}</div>
              <div className="metric-caption">Automated webhook reviews</div>
            </article>

            <article className="metric-card">
              <div className="metric-label">Average Score</div>
              <div className="metric-value">
                {stats?.total_prs_reviewed ? `${stats.average_score}` : '—'}
              </div>
              <div className="metric-caption">Out of 100 across completed PRs</div>
            </article>

            <article className="metric-card">
              <div className="metric-label">High-Severity Issues</div>
              <div className="metric-value">{stats?.high_severity_issues ?? 0}</div>
              <div className="metric-caption">Critical bugs & security catches</div>
            </article>

            <article className="metric-card">
              <div className="metric-label">Repos Connected</div>
              <div className="metric-value">{stats?.repos_connected ?? 0}</div>
              <div className="metric-caption">Active pull_request webhooks</div>
            </article>
          </section>

          <section className="card-outlined" style={{ marginBottom: '1.8rem' }}>
            <div className="chart-header">
              <div>
                <div className="page-eyebrow">Quality Trajectory</div>
                <h2 style={{ fontSize: '1.55rem' }}>Score Over Time</h2>
              </div>
              <span style={{ color: 'var(--pink)', fontSize: '0.88rem' }}>
                Last {stats?.score_trend?.length ?? 0} completed reviews
              </span>
            </div>
            <ScoreTrendChart data={stats?.score_trend ?? []} />
          </section>

          <section className="card-outlined">
            <div className="chart-header">
              <div>
                <div className="page-eyebrow">Activity</div>
                <h2 style={{ fontSize: '1.55rem' }}>Recent Reviews</h2>
              </div>
              <Link to="/reviews" className="btn btn-outline btn-sm">
                View All Reviews
              </Link>
            </div>

            {!stats?.recent_reviews?.length ? (
              <EmptyState
                title="No pull request reviews yet"
                description="Enable automated reviews on a repository, then open or update a pull request to see ReviewRocket in action."
                action={
                  <Link to="/repositories" className="btn btn-pink btn-sm">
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

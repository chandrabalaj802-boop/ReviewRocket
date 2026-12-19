import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingState from '../components/LoadingState';
import SeverityBadge from '../components/SeverityBadge';
import { useToast } from '../context/ToastContext';

export default function ReviewDetailPage() {
  const { id } = useParams();
  const [review, setReview] = useState(null);
  const [loading, setLoading] = useState(true);
  const { showToast } = useToast();

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await api.getReviewDetail(id);
        if (active) setReview(data);
      } catch (err) {
        if (active) showToast(err.message || 'Failed to load review details.', 'error');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [id, showToast]);

  if (loading) {
    return <LoadingState message="Loading pull request report…" />;
  }

  if (!review) {
    return (
      <EmptyState
        title="Review not found"
        description="This review may have been removed or belongs to another account."
        action={
          <Link to="/reviews" className="btn btn-pink btn-sm">
            Back to Reviews
          </Link>
        }
      />
    );
  }

  return (
    <div>
      <div style={{ marginBottom: '1rem' }}>
        <Link to="/reviews" className="btn btn-outline btn-sm">
          ← All Reviews
        </Link>
      </div>

      <header className="page-header">
        <div>
          <div className="page-eyebrow">
            {review.repo_name} · PR #{review.pr_number}
          </div>
          <h1 className="page-title">{review.title}</h1>
          <p className="page-subtitle">
            By @{review.author || 'unknown'}
            {review.branch ? ` · Branch: ${review.branch}` : ''} ·{' '}
            {review.files_reviewed} file(s) reviewed, {review.files_skipped} skipped
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.9rem', flexWrap: 'wrap' }}>
          <div
            className="card-pink"
            style={{ padding: '0.75rem 1.35rem', textAlign: 'center', borderRadius: 16 }}
          >
            <div style={{ fontSize: '0.68rem', letterSpacing: '0.14em', textTransform: 'uppercase' }}>
              Score
            </div>
            <div
              style={{
                fontFamily: 'var(--font-display)',
                fontStyle: 'italic',
                fontWeight: 700,
                fontSize: '1.9rem',
                lineHeight: 1.05,
              }}
            >
              {review.score} / 100
            </div>
          </div>
          {review.pr_url && (
            <a
              href={review.pr_url}
              target="_blank"
              rel="noreferrer"
              className="btn btn-outline btn-sm"
            >
              View on GitHub ↗
            </a>
          )}
        </div>
      </header>

      {review.status === 'failed' && (
        <div
          className="card-outlined"
          style={{ borderColor: 'var(--sev-high-border)', marginBottom: '1.5rem' }}
        >
          <strong style={{ color: 'var(--sev-high-text)' }}>Review failed:</strong>{' '}
          {review.error_message || 'An unexpected error occurred during analysis.'}
        </div>
      )}

      {/* Top 3 Fixes */}
      <section className="top-fixes-box">
        <h2>Top 3 Fixes</h2>
        {review.top_fixes?.length ? (
          <ol className="top-fixes-list">
            {review.top_fixes.slice(0, 3).map((fix, idx) => (
              <li key={idx}>{fix}</li>
            ))}
          </ol>
        ) : (
          <p style={{ margin: 0 }}>No priority fixes required for this pull request.</p>
        )}
      </section>

      {/* Issues grouped by file */}
      <section>
        <div className="page-eyebrow">Detailed Findings</div>
        <h2 style={{ fontSize: '1.7rem', marginBottom: '1.1rem' }}>
          Issues Grouped by File ({review.issue_count})
        </h2>

        {!review.issues_by_file?.length ? (
          <EmptyState
            title="Clean pull request!"
            description="ReviewRocket found zero high or medium severity issues in the reviewed diff."
          />
        ) : (
          review.issues_by_file.map((group) => (
            <div key={group.file} className="file-group-card">
              <div className="file-group-header">
                <span>{group.file}</span>
                <span className="badge badge-lang">
                  {group.issues.length} {group.issues.length === 1 ? 'issue' : 'issues'}
                </span>
              </div>

              {group.issues.map((item) => (
                <div key={item.id} className="issue-item">
                  <div className="issue-meta">
                    <SeverityBadge severity={item.severity} />
                    {item.line_hint && <span className="line-hint">{item.line_hint}</span>}
                    {item.language && <span className="badge badge-lang">{item.language}</span>}
                  </div>
                  <p style={{ margin: 0 }}>{item.issue}</p>
                  <div className="issue-fix-box">
                    <strong>Suggested fix:</strong> {item.fix}
                  </div>
                </div>
              ))}
            </div>
          ))
        )}
      </section>
    </div>
  );
}

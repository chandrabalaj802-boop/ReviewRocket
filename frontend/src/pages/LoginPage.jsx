import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import RocketAnimation from '../components/RocketAnimation';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const LAUNCH_DURATION_MS = 3000;

export default function LoginPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user, loading, refreshUser } = useAuth();
  const { showToast } = useToast();

  const [launching, setLaunching] = useState(false);
  const [redirecting, setRedirecting] = useState(false);
  const startedRef = useRef(false);

  const authStatus = searchParams.get('auth');
  const oauthError = searchParams.get('error');

  // Show OAuth errors if GitHub callback redirected back with an error code
  useEffect(() => {
    if (!oauthError) return;
    const readable =
      oauthError === 'invalid_oauth_state'
        ? 'OAuth session check failed. Please try signing in again.'
        : oauthError === 'oauth_failed'
          ? 'GitHub sign-in failed. Verify backend/.env credentials and callback URL.'
          : `GitHub sign-in cancelled: ${oauthError}`;
    showToast(readable, 'error');
  }, [oauthError, showToast]);

  // After GitHub OAuth returns (?auth=success), play rocket launch animation first, then enter /dashboard
  useEffect(() => {
    if (authStatus !== 'success' || startedRef.current) return;
    startedRef.current = true;

    let timerId;
    (async () => {
      setLaunching(true);
      const me = await refreshUser();
      if (!me) {
        setLaunching(false);
        showToast('Could not establish session cookie. Check CORS and backend URL.', 'error');
        return;
      }
      timerId = window.setTimeout(() => {
        navigate('/dashboard', { replace: true });
      }, LAUNCH_DURATION_MS);
    })();

    return () => {
      if (timerId) window.clearTimeout(timerId);
    };
  }, [authStatus, navigate, refreshUser, showToast]);

  // If already logged in and not returning from OAuth, send straight to dashboard
  useEffect(() => {
    if (!loading && user && authStatus !== 'success' && !launching) {
      navigate('/dashboard', { replace: true });
    }
  }, [loading, user, authStatus, launching, navigate]);

  const handleGitHubLogin = () => {
    setRedirecting(true);
    setLaunching(true);
    window.setTimeout(() => {
      window.location.href = api.githubLoginUrl();
    }, LAUNCH_DURATION_MS);
  };

  const buttonDisabled = launching || redirecting;

  return (
    <div className="login-page">
      <RocketAnimation launching={launching || redirecting} />

      {launching || redirecting ? (
        <div className="launch-screen" role="status" aria-live="polite">
          <h1>Signing you in...</h1>
          <p>Launching your dashboard.</p>
        </div>
      ) : null}

      <div className={`login-card ${launching || redirecting ? 'login-card-hidden' : ''}`}>
        <div className="login-eyebrow">Welcome Aboard</div>
        <h1>ReviewRocket</h1>
        <p>
          {launching
            ? 'Authentication confirmed — launching your dashboard…'
            : 'Sign in with GitHub to connect repositories and automate pull request code reviews.'}
        </p>

        <button
          type="button"
          className="btn btn-pink btn-lg"
          style={{ width: '100%' }}
          onClick={handleGitHubLogin}
          disabled={buttonDisabled}
        >
          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="currentColor"
            aria-hidden="true"
          >
            <path d="M12 .5C5.65.5.5 5.65.5 12a11.5 11.5 0 0 0 7.86 10.92c.58.1.79-.25.79-.56v-2.02c-3.2.7-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.71 1.26 3.37.96.1-.75.4-1.26.73-1.55-2.55-.29-5.23-1.28-5.23-5.68 0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.16 1.18a10.9 10.9 0 0 1 5.76 0c2.2-1.49 3.16-1.18 3.16-1.18.62 1.58.23 2.75.11 3.04.74.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.39-5.25 5.67.41.36.78 1.06.78 2.13v3.16c0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z" />
          </svg>
          Login with GitHub
        </button>

        <div>
          <Link to="/" className="login-back">
            Back to home
          </Link>
        </div>
      </div>
    </div>
  );
}

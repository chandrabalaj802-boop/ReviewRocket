/**
 * API client wrapper using VITE_API_URL (public URL only; credentials sent via httpOnly cookie).
 */

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '');

export async function apiRequest(path, options = {}) {
  const url = `${API_URL}${path}`;
  const response = await fetch(url, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (response.status === 204) {
    return null;
  }

  let data = null;
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    data = await response.json();
  }

  if (!response.ok) {
    const message = data?.detail || data?.message || `Request failed (${response.status})`;
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }

  return data;
}

export const api = {
  getMe: () => apiRequest('/api/me'),
  logout: () => apiRequest('/auth/logout', { method: 'POST' }),
  getStats: () => apiRequest('/api/stats'),
  getRepos: () => apiRequest('/api/repos'),
  enableRepo: (repoId) => apiRequest(`/api/repos/${repoId}/enable`, { method: 'POST' }),
  disableRepo: (repoId) => apiRequest(`/api/repos/${repoId}/disable`, { method: 'POST' }),
  getReviews: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest(`/api/reviews${suffix}`);
  },
  getReviewDetail: (id) => apiRequest(`/api/reviews/${id}`),
  getSettings: () => apiRequest('/api/settings'),
  updateSettings: (payload) =>
    apiRequest('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  githubLoginUrl: () => `${API_URL}/auth/github/login`,
};

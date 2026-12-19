import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: '◈' },
  { to: '/repositories', label: 'Repositories', icon: '⌘' },
  { to: '/reviews', label: 'Reviews', icon: '✦' },
  { to: '/settings', label: 'Settings', icon: '⚙' },
];

export default function Layout({ children }) {
  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const handleLogout = async () => {
    try {
      await logout();
      showToast('Signed out successfully.', 'success');
      navigate('/');
    } catch (err) {
      showToast(err.message || 'Failed to sign out.', 'error');
    }
  };

  return (
    <div className="app-shell">
      {/* Mobile Header */}
      <header className="mobile-topbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <span className="brand-mark" style={{ width: 30, height: 30, fontSize: '1rem' }}>
            R
          </span>
          <span className="brand-name" style={{ fontSize: '1.15rem' }}>
            ReviewRocket
          </span>
        </div>
        <button
          type="button"
          className="btn btn-outline btn-sm"
          onClick={() => setDrawerOpen((prev) => !prev)}
          aria-label="Toggle navigation"
        >
          {drawerOpen ? 'Close' : 'Menu'}
        </button>
      </header>

      <div
        className={`sidebar-backdrop ${drawerOpen ? 'open' : ''}`}
        onClick={() => setDrawerOpen(false)}
      />

      {/* Sidebar */}
      <aside className={`sidebar ${drawerOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">R</div>
          <span className="brand-name">ReviewRocket</span>
        </div>

        <nav className="sidebar-nav" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
              onClick={() => setDrawerOpen(false)}
            >
              <span className="nav-icon" aria-hidden="true">
                {item.icon}
              </span>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          {user?.avatar ? (
            <img src={user.avatar} alt={user.username} className="user-avatar" />
          ) : (
            <div className="user-avatar">
              {(user?.username || 'U')[0].toUpperCase()}
            </div>
          )}
          <div className="user-meta">
            <div className="user-name">{user?.name || user?.username}</div>
            <div className="user-handle">@{user?.username}</div>
          </div>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            style={{ padding: '0.35rem 0.65rem', fontSize: '0.78rem' }}
            onClick={handleLogout}
            title="Sign out"
          >
            Out
          </button>
        </div>
      </aside>

      <main className="app-main">{children}</main>
    </div>
  );
}

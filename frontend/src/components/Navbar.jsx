import React, { useState } from 'react';

export default function Navbar({
  activeTab,
  setActiveTab,
  currentWorkspace,
  setCurrentWorkspace,
  workspaces,
  onCreateWorkspace,
  stats,
  health,
}) {
  const [showModal, setShowModal] = useState(false);
  const [newWsName, setNewWsName] = useState('');
  const [newWsDesc, setNewWsDesc] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState('');

  const isHealthy = health ? health.status === 'healthy' : Boolean(stats);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    setCreating(true);
    setError('');
    try {
      await onCreateWorkspace(newWsName.trim(), newWsDesc.trim());
      setNewWsName('');
      setNewWsDesc('');
      setShowModal(false);
    } catch (err) {
      setError(err.message || 'Could not create workspace');
    } finally {
      setCreating(false);
    }
  };

  return (
    <>
      <header className="navbar">
        <div className="navbar-brand">
          <div className="brand-icon" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
            </svg>
          </div>
          <span className="brand-title">Aegis Knowledge</span>
        </div>

        <nav className="navbar-nav" aria-label="Primary navigation">
          <button
            type="button"
            className={`nav-tab ${activeTab === 'chat' ? 'active' : ''}`}
            onClick={() => setActiveTab('chat')}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
            </svg>
            Assistant Chat
          </button>

          <button
            type="button"
            className={`nav-tab ${activeTab === 'documents' ? 'active' : ''}`}
            onClick={() => setActiveTab('documents')}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <line x1="16" y1="13" x2="8" y2="13" />
              <line x1="16" y1="17" x2="8" y2="17" />
              <polyline points="10 9 9 9 8 9" />
            </svg>
            Ingestion & Docs
          </button>

          <button
            type="button"
            className={`nav-tab ${activeTab === 'search' ? 'active' : ''}`}
            onClick={() => setActiveTab('search')}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
            Search Explorer
          </button>

          <button
            type="button"
            className={`nav-tab ${activeTab === 'dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('dashboard')}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="3" width="7" height="7" />
              <rect x="14" y="3" width="7" height="7" />
              <rect x="14" y="14" width="7" height="7" />
              <rect x="3" y="14" width="7" height="7" />
            </svg>
            System Health
          </button>
        </nav>

        <div className="navbar-status">
          <span className={`badge ${isHealthy ? 'badge-success' : 'badge-danger'}`}>
            <span
              style={{
                width: 6,
                height: 6,
                borderRadius: '50%',
                background: isHealthy ? '#10b981' : '#ef4444',
                display: 'inline-block',
              }}
            />
            {isHealthy ? 'Operational' : 'Offline'}
          </span>

          {stats && (
            <span className="badge badge-model">
              {stats.llm_provider.toUpperCase()} AI
            </span>
          )}

          <div className="workspace-control">
            <select
              aria-label="Active workspace"
              className="workspace-select"
              value={currentWorkspace}
              onChange={(e) => setCurrentWorkspace(e.target.value)}
            >
              {(workspaces && workspaces.length > 0
                ? workspaces
                : [
                    { id: 'default', name: 'Default Workspace' },
                    { id: 'engineering', name: 'Engineering' },
                    { id: 'product', name: 'Product' },
                  ]
              ).map((ws) => (
                <option key={ws.id} value={ws.id}>
                  Workspace: {ws.name}
                </option>
              ))}
            </select>

            <button
              type="button"
              className="btn-secondary"
              style={{ padding: '0.35rem 0.6rem', fontSize: '0.78rem' }}
              onClick={() => setShowModal(true)}
              title="Create new workspace"
            >
              + New
            </button>
          </div>
        </div>
      </header>

      {showModal && (
        <div className="modal-backdrop" onClick={() => setShowModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header" style={{ marginBottom: '1rem' }}>
              <h3 className="drawer-title">Create Workspace</h3>
              <button type="button" className="btn-icon" onClick={() => setShowModal(false)} aria-label="Close">
                ✕
              </button>
            </div>
            <form onSubmit={handleCreate} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem' }}>
                  Workspace Name
                </label>
                <input
                  type="text"
                  className="search-input"
                  style={{ width: '100%' }}
                  placeholder="e.g., Security & Compliance"
                  value={newWsName}
                  onChange={(e) => setNewWsName(e.target.value)}
                  autoFocus
                  required
                />
              </div>
              <div>
                <label style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem' }}>
                  Description (Optional)
                </label>
                <input
                  type="text"
                  className="search-input"
                  style={{ width: '100%' }}
                  placeholder="Isolated knowledge base for..."
                  value={newWsDesc}
                  onChange={(e) => setNewWsDesc(e.target.value)}
                />
              </div>
              {error && (
                <div style={{ fontSize: '0.8rem', color: 'var(--danger)' }}>{error}</div>
              )}
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.4rem' }}>
                <button type="button" className="btn-secondary" onClick={() => setShowModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={creating || !newWsName.trim()}>
                  {creating ? 'Creating...' : 'Create Workspace'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

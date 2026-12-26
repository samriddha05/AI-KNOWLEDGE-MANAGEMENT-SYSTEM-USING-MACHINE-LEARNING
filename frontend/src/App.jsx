import React, { useState, useEffect, useCallback } from 'react';
import Navbar from './components/Navbar';
import ChatView from './components/ChatView';
import DocumentManager from './components/DocumentManager';
import SearchExplorer from './components/SearchExplorer';
import StatusDashboard from './components/StatusDashboard';
import CitationDrawer from './components/CitationDrawer';
import { api } from './services/api';

export default function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [currentWorkspace, setCurrentWorkspace] = useState('default');
  const [workspaces, setWorkspaces] = useState([]);
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [selectedCitation, setSelectedCitation] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [docsVersion, setDocsVersion] = useState(0);

  const notify = useCallback((message, type = 'info') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  }, []);

  const fetchMetrics = useCallback(async () => {
    try {
      const [statsData, healthData] = await Promise.all([api.getStats(), api.getHealth()]);
      setStats(statsData);
      setHealth(healthData);
    } catch {
      setHealth({ status: 'offline', database: 'unreachable' });
    }
  }, []);

  const fetchWorkspaces = useCallback(async () => {
    try {
      const data = await api.listWorkspaces();
      setWorkspaces(data);
    } catch {
      // Fallback handled by Navbar
    }
  }, []);

  useEffect(() => {
    fetchMetrics();
    fetchWorkspaces();

    const pollIfVisible = () => {
      if (document.visibilityState === 'visible') {
        fetchMetrics();
      }
    };

    const interval = setInterval(pollIfVisible, 15000);
    document.addEventListener('visibilitychange', pollIfVisible);
    return () => {
      clearInterval(interval);
      document.removeEventListener('visibilitychange', pollIfVisible);
    };
  }, [fetchMetrics, fetchWorkspaces]);

  const handleCreateWorkspace = async (name, description) => {
    const created = await api.createWorkspace(name, description);
    await fetchWorkspaces();
    setCurrentWorkspace(created.id);
    notify(`Workspace "${created.name}" created.`, 'success');
    fetchMetrics();
  };

  return (
    <div className="app-container">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        currentWorkspace={currentWorkspace}
        setCurrentWorkspace={setCurrentWorkspace}
        workspaces={workspaces}
        onCreateWorkspace={handleCreateWorkspace}
        stats={stats}
        health={health}
      />

      <main className="main-content">
        <div className={`tab-panel ${activeTab === 'chat' ? '' : 'tab-hidden'}`}>
          <ChatView
            currentWorkspace={currentWorkspace}
            docsVersion={docsVersion}
            onSelectCitation={setSelectedCitation}
            onRefreshStats={fetchMetrics}
            notify={notify}
          />
        </div>

        <div className={`tab-panel ${activeTab === 'documents' ? '' : 'tab-hidden'}`}>
          <DocumentManager
            currentWorkspace={currentWorkspace}
            onRefreshStats={fetchMetrics}
            onDocumentsChanged={() => setDocsVersion((v) => v + 1)}
            notify={notify}
          />
        </div>

        <div className={`tab-panel ${activeTab === 'search' ? '' : 'tab-hidden'}`}>
          <SearchExplorer
            currentWorkspace={currentWorkspace}
            onSelectCitation={setSelectedCitation}
          />
        </div>

        <div className={`tab-panel ${activeTab === 'dashboard' ? '' : 'tab-hidden'}`}>
          <StatusDashboard
            stats={stats}
            health={health}
            onRefresh={fetchMetrics}
          />
        </div>
      </main>

      {/* Slide-out Citation Inspection Drawer */}
      <CitationDrawer
        citation={selectedCitation}
        onClose={() => setSelectedCitation(null)}
      />

      {/* Non-blocking Toast Stack */}
      {toasts.length > 0 && (
        <div className="toast-stack" aria-live="polite">
          {toasts.map((t) => (
            <div key={t.id} className={`toast-item ${t.type}`}>
              <span>{t.message}</span>
              <button
                type="button"
                className="btn-icon"
                style={{ padding: '0.1rem 0.35rem' }}
                onClick={() => setToasts((prev) => prev.filter((item) => item.id !== t.id))}
                aria-label="Dismiss notification"
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

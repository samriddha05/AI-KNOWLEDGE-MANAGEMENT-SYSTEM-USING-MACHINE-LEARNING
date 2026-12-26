import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';

export default function StatusDashboard({ stats, health, onRefresh }) {
  const [refreshing, setRefreshing] = useState(false);
  const [recentFeedback, setRecentFeedback] = useState([]);

  const loadFeedback = useCallback(async () => {
    try {
      const items = await api.getRecentFeedback(null, 8);
      setRecentFeedback(items);
    } catch {
      // ignore offline
    }
  }, []);

  useEffect(() => {
    loadFeedback();
  }, [loadFeedback, stats?.feedback_positive, stats?.feedback_negative]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await Promise.all([onRefresh?.(), loadFeedback()]);
    } finally {
      setRefreshing(false);
    }
  };

  const formatUptime = (seconds) => {
    if (!seconds && seconds !== 0) return '—';
    const hrs = Math.floor(seconds / 3600);
    const mins = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    return `${hrs}h ${mins}m ${secs}s`;
  };

  const totalFeedback = (stats?.feedback_positive ?? 0) + (stats?.feedback_negative ?? 0);
  const satisfactionRate =
    totalFeedback > 0 ? Math.round(((stats?.feedback_positive ?? 0) / totalFeedback) * 100) : null;

  const isHealthy = health?.status === 'healthy';

  return (
    <div className="page-container">
      <div className="page-header">
        <div>
          <h2 className="page-title">System Health & Telemetry</h2>
          <p className="page-subtitle">
            Live status of API services, database connectivity, vector retrieval engine, and RAG feedback metrics.
          </p>
        </div>

        <button type="button" className="btn-primary" onClick={handleRefresh} disabled={refreshing}>
          {refreshing ? 'Refreshing...' : '↻ Refresh Metrics'}
        </button>
      </div>

      {/* Metric Cards Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.1rem', marginBottom: '1.5rem' }}>
        <div className="glass-panel" style={{ padding: '1.35rem' }}>
          <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem', textTransform: 'uppercase', marginBottom: '0.45rem' }}>
            Indexed Documents
          </div>
          <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            {stats?.indexed_documents ?? stats?.total_documents ?? 0}
          </div>
          <div style={{ fontSize: '0.8rem', color: stats?.failed_documents ? 'var(--warning)' : 'var(--success)', marginTop: '0.25rem' }}>
            {stats?.total_workspaces ?? 0} active workspaces
            {stats?.failed_documents ? ` • ${stats.failed_documents} failed` : ''}
          </div>
        </div>

        <div className="glass-panel" style={{ padding: '1.35rem' }}>
          <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem', textTransform: 'uppercase', marginBottom: '0.45rem' }}>
            Embedded Chunks
          </div>
          <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--accent-secondary)' }}>
            {stats?.total_chunks ?? 0}
          </div>
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
            Target: 512 tokens / chunk (64 overlap)
          </div>
        </div>

        <div className="glass-panel" style={{ padding: '1.35rem' }}>
          <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem', textTransform: 'uppercase', marginBottom: '0.45rem' }}>
            Conversations Served
          </div>
          <div style={{ fontSize: '2rem', fontWeight: 700, color: 'var(--text-accent)' }}>
            {stats?.total_conversations ?? 0}
          </div>
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
            {stats?.total_messages ?? 0} persisted messages
          </div>
        </div>

        <div className="glass-panel" style={{ padding: '1.35rem' }}>
          <div style={{ color: 'var(--text-muted)', fontSize: '0.75rem', textTransform: 'uppercase', marginBottom: '0.45rem' }}>
            Answer Feedback
          </div>
          <div style={{ fontSize: '2rem', fontWeight: 700, color: satisfactionRate === null ? 'var(--text-muted)' : 'var(--success)' }}>
            {satisfactionRate === null ? '—' : `${satisfactionRate}%`}
          </div>
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
            👍 {stats?.feedback_positive ?? 0} • 👎 {stats?.feedback_negative ?? 0} ratings
          </div>
        </div>
      </div>

      {/* Architectural Configuration Details */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.25rem', marginBottom: '1.25rem' }}>
        <div className="glass-panel" style={{ padding: '1.4rem' }}>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 600, marginBottom: '1rem' }}>
            Live Service Diagnostics
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.86rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>API Status</span>
              <span style={{ fontWeight: 600, color: isHealthy ? 'var(--success)' : 'var(--danger)' }}>
                {health ? `${health.status.toUpperCase()} (v${health.version})` : 'Checking...'}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>Database Connection</span>
              <span style={{ fontWeight: 600, color: health?.database === 'connected' ? 'var(--success)' : 'var(--warning)' }}>
                {health?.database || 'unknown'}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>Uptime</span>
              <span style={{ fontWeight: 600, fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>
                {formatUptime(stats?.uptime_seconds)}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>Environment</span>
              <span style={{ fontWeight: 600, color: 'var(--text-accent)' }}>{health?.environment || 'development'}</span>
            </div>
          </div>
        </div>

        <div className="glass-panel" style={{ padding: '1.4rem' }}>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 600, marginBottom: '1rem' }}>
            RAG Engine Configuration
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.86rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>Vector Engine</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{stats?.vector_engine || '—'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>LLM Synthesis Provider</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{stats?.llm_provider || '—'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>Embedding Provider</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{stats?.embedding_provider || '—'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <span style={{ color: 'var(--text-muted)' }}>Retrieval Pipeline</span>
              <span style={{ fontWeight: 600, color: 'var(--success)' }}>ACL Pre-Filter + Dense + BM25 RRF</span>
            </div>
          </div>
        </div>
      </div>

      {/* Compact Recent Feedback Log */}
      <div className="glass-panel" style={{ padding: '1.35rem' }}>
        <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '0.75rem' }}>
          Recent Answer Feedback
        </h3>
        {recentFeedback.length === 0 ? (
          <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
            No ratings submitted yet. Use 👍 / 👎 in Assistant Chat to log retrieval quality feedback.
          </div>
        ) : (
          <div className="table-scroll">
            <table className="doc-table">
              <thead>
                <tr>
                  <th>Rating</th>
                  <th>Query</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {recentFeedback.map((fb) => (
                  <tr key={fb.id}>
                    <td>
                      <span className={`badge ${fb.rating === 1 ? 'badge-success' : 'badge-danger'}`}>
                        {fb.rating === 1 ? '👍 Helpful' : '👎 Needs Work'}
                      </span>
                    </td>
                    <td style={{ color: 'var(--text-primary)', maxWidth: 380, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {fb.query}
                    </td>
                    <td style={{ color: 'var(--text-muted)' }}>{fb.comment || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

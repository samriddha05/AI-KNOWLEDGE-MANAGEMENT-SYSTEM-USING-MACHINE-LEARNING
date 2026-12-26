import React, { useEffect, useState } from 'react';
import { api } from '../services/api';

export default function CitationDrawer({ citation, onClose }) {
  const [copied, setCopied] = useState(false);
  const [showContext, setShowContext] = useState(false);
  const [contextData, setContextData] = useState(null);
  const [loadingContext, setLoadingContext] = useState(false);

  useEffect(() => {
    if (!citation) return;
    setCopied(false);
    setShowContext(false);
    setContextData(null);
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [citation, onClose]);

  if (!citation) return null;

  const excerptText = citation.full_content || citation.snippet || citation.content || 'No snippet text available.';
  const canLoadContext = Boolean(citation.document_id && citation.chunk_id);

  const handleToggleContext = async () => {
    if (showContext) {
      setShowContext(false);
      return;
    }
    setShowContext(true);
    if (contextData || !canLoadContext) return;
    setLoadingContext(true);
    try {
      const data = await api.getChunkContext(citation.document_id, citation.chunk_id);
      setContextData(data);
    } catch {
      setContextData({ error: true });
    } finally {
      setLoadingContext(false);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(excerptText);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="drawer-backdrop" onClick={onClose} role="dialog" aria-modal="true" aria-label="Source Citation Details">
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem' }}>
            <span className="citation-pill" style={{ fontSize: '0.88rem', padding: '0.2rem 0.55rem' }}>
              [{citation.index || 1}]
            </span>
            <h3 className="drawer-title">Source Citation</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="btn-icon"
            style={{ fontSize: '1.15rem', padding: '0.25rem 0.55rem' }}
            aria-label="Close citation drawer"
          >
            ✕
          </button>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>
              Document Title
            </div>
            <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: '0.98rem' }}>
              {citation.document_title || 'Untitled Document'}
            </div>
          </div>

          <div style={{ display: 'flex', gap: '1.25rem', flexWrap: 'wrap' }}>
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>
                Relevance Score
              </div>
              <span className="score-badge">
                {((citation.score || 0) * 100).toFixed(1)}% match
              </span>
            </div>

            {citation.uri && (
              <div style={{ minWidth: 0, flex: 1 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '0.2rem' }}>
                  Source URI
                </div>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-accent)', wordBreak: 'break-all' }}>
                  {citation.uri}
                </span>
              </div>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
              Verified Source Excerpt
            </span>
            <div style={{ display: 'flex', gap: '0.35rem' }}>
              {canLoadContext && (
                <button type="button" className="btn-icon" onClick={handleToggleContext}>
                  {showContext ? 'Hide Context' : 'Context (±1)'}
                </button>
              )}
              <button type="button" className="btn-icon" onClick={handleCopy}>
                {copied ? '✓ Copied' : 'Copy Excerpt'}
              </button>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', overflowY: 'auto' }}>
            {showContext && loadingContext && <div className="skeleton" style={{ height: 60 }} />}

            {showContext && contextData?.previous && (
              <div className="context-neighbor-card">
                <div style={{ fontSize: '0.7rem', color: 'var(--text-accent)', marginBottom: '0.25rem' }}>
                  Previous (Chunk #{contextData.previous.chunk_index})
                </div>
                {contextData.previous.content}
              </div>
            )}

            <div className="chunk-card">{excerptText}</div>

            {showContext && contextData?.next && (
              <div className="context-neighbor-card">
                <div style={{ fontSize: '0.7rem', color: 'var(--text-accent)', marginBottom: '0.25rem' }}>
                  Next (Chunk #{contextData.next.chunk_index})
                </div>
                {contextData.next.content}
              </div>
            )}
          </div>
        </div>

        <div style={{ marginTop: 'auto', paddingTop: '0.85rem', borderTop: '1px solid var(--border-subtle)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            Chunk ID: {citation.chunk_id ? citation.chunk_id.slice(0, 12) : 'N/A'}
          </span>
          <button type="button" className="btn-primary" style={{ padding: '0.45rem 0.95rem', fontSize: '0.8rem' }} onClick={onClose}>
            Done
          </button>
        </div>
      </div>
    </div>
  );
}

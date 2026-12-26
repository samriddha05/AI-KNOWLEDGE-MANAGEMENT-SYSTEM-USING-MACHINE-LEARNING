import React, { useState, useRef } from 'react';
import { api } from '../services/api';

const ROLE_PRESETS = {
  engineering: ['engineering', 'general', 'public'],
  product: ['product', 'general', 'public'],
  legal: ['legal', 'general', 'public'],
  marketing: ['marketing', 'public'], // Intentionally excludes engineering & general to verify ACL isolation
  public: ['public'],
  admin: ['admin'],
};

const ALL_ROLES = ['engineering', 'product', 'legal', 'marketing', 'general', 'public', 'admin'];

const SAMPLE_QUERIES = [
  'pgvector architecture',
  'ACL permission filtering',
  'chunking and overlap',
  'hybrid search RRF',
];

function highlightQueryTerms(text, query) {
  if (!text || !query) return text;
  const terms = Array.from(
    new Set(
      query
        .toLowerCase()
        .match(/\b[a-z0-9_-]{2,}\b/g) || []
    )
  ).slice(0, 8);
  if (terms.length === 0) return text;

  const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = text.split(regex);
  const termSet = new Set(terms);

  return parts.map((part, idx) =>
    termSet.has(part.toLowerCase()) ? (
      <mark key={idx} className="search-highlight">
        {part}
      </mark>
    ) : (
      part
    )
  );
}

export default function SearchExplorer({ currentWorkspace, onSelectCitation }) {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(5);
  const [denseWeight, setDenseWeight] = useState(0.5);
  const [selectedRoles, setSelectedRoles] = useState(ROLE_PRESETS.engineering);
  const [results, setResults] = useState([]);
  const [isSearching, setIsSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [latencyMs, setLatencyMs] = useState(null);
  const [error, setError] = useState('');
  const abortRef = useRef(null);

  const toggleRole = (role) => {
    setSelectedRoles((prev) => {
      if (prev.includes(role)) {
        return prev.length > 1 ? prev.filter((r) => r !== role) : prev;
      }
      return [...prev, role];
    });
  };

  const applyPreset = (presetKey) => {
    if (ROLE_PRESETS[presetKey]) {
      setSelectedRoles(ROLE_PRESETS[presetKey]);
    }
  };

  const runSearch = async (queryOverride = null) => {
    const q = (queryOverride ?? query).trim();
    if (!q) return;

    if (queryOverride) setQuery(queryOverride);
    if (abortRef.current) abortRef.current.abort();

    const controller = new AbortController();
    abortRef.current = controller;

    setIsSearching(true);
    setHasSearched(true);
    setError('');
    const t0 = performance.now();

    try {
      const data = await api.search(
        q,
        currentWorkspace,
        selectedRoles,
        topK,
        denseWeight,
        controller.signal
      );
      setLatencyMs(Math.round(performance.now() - t0));
      setResults(data.results || []);
    } catch (err) {
      if (err?.name === 'AbortError') return;
      setError(err.message || 'Search request failed.');
      setResults([]);
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <div className="page-container" style={{ maxWidth: 1120 }}>
      <div className="page-header">
        <div>
          <h2 className="page-title">Hybrid Search & RRF Explorer</h2>
          <p className="page-subtitle">
            Evaluate permission-aware retrieval combining dense semantic vectors with sparse lexical matching.
          </p>
        </div>
      </div>

      <div className="glass-panel" style={{ padding: '1.4rem', marginBottom: '1.5rem' }}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runSearch();
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}
        >
          <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
            <input
              type="text"
              className="search-input"
              placeholder="Enter search query or concept (e.g., 'pgvector architecture', 'retrieval latency')..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button type="submit" className="btn-primary" disabled={isSearching || !query.trim()}>
              {isSearching ? 'Searching...' : 'Run Hybrid Search'}
            </button>
          </div>

          {/* Quick Samples */}
          <div className="chip-group">
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Quick test:</span>
            {SAMPLE_QUERIES.map((sq) => (
              <button
                key={sq}
                type="button"
                className="role-chip"
                onClick={() => runSearch(sq)}
              >
                {sq}
              </button>
            ))}
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
              gap: '1rem',
              paddingTop: '0.85rem',
              borderTop: '1px solid var(--border-subtle)',
            }}
          >
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
                <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  Simulated User ACLs
                </label>
                <select
                  className="workspace-select"
                  style={{ padding: '0.2rem 0.5rem', fontSize: '0.74rem' }}
                  onChange={(e) => applyPreset(e.target.value)}
                  defaultValue="engineering"
                  aria-label="ACL Role Preset"
                >
                  <option value="engineering">Preset: Engineering</option>
                  <option value="product">Preset: Product</option>
                  <option value="legal">Preset: Legal</option>
                  <option value="marketing">Preset: Marketing (Restricted)</option>
                  <option value="public">Preset: Public Only</option>
                  <option value="admin">Preset: Admin (All ACLs)</option>
                </select>
              </div>
              <div className="chip-group">
                {ALL_ROLES.map((role) => (
                  <button
                    key={role}
                    type="button"
                    className={`role-chip ${selectedRoles.includes(role) ? 'selected' : ''}`}
                    onClick={() => toggleRole(role)}
                  >
                    {role}
                  </button>
                ))}
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem' }}>
                <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', minWidth: 95 }}>
                  Top-K Results:
                </label>
                <input
                  type="range"
                  min="1"
                  max="12"
                  value={topK}
                  onChange={(e) => setTopK(parseInt(e.target.value, 10))}
                  style={{ flex: 1, accentColor: 'var(--accent-primary)', cursor: 'pointer' }}
                />
                <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-accent)', minWidth: 24, textAlign: 'right' }}>
                  {topK}
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem' }}>
                <label style={{ fontSize: '0.78rem', color: 'var(--text-muted)', minWidth: 95 }}>
                  Dense Weight:
                </label>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.1"
                  value={denseWeight}
                  onChange={(e) => setDenseWeight(parseFloat(e.target.value))}
                  style={{ flex: 1, accentColor: 'var(--accent-secondary)', cursor: 'pointer' }}
                />
                <span style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--accent-secondary)', minWidth: 55, textAlign: 'right' }}>
                  {Math.round(denseWeight * 100)}% vec
                </span>
              </div>
            </div>
          </div>
        </form>
      </div>

      {error && (
        <div className="glass-panel" style={{ padding: '1rem 1.25rem', marginBottom: '1rem', borderColor: 'rgba(239, 68, 68, 0.45)', color: '#fca5a5' }}>
          ⚠ {error}
        </div>
      )}

      {/* Results Section */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.9rem' }}>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 600 }}>
            Ranked Results {hasSearched && `(${results.length})`}
          </h3>
          {latencyMs !== null && hasSearched && (
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              {latencyMs} ms • roles: [{selectedRoles.join(', ')}]
            </span>
          )}
        </div>

        {isSearching && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div className="skeleton" style={{ height: 110 }} />
            <div className="skeleton" style={{ height: 110 }} />
          </div>
        )}

        {!isSearching && hasSearched && results.length === 0 && !error && (
          <div className="glass-panel" style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            No accessible chunks matched your query under roles <strong>[{selectedRoles.join(', ')}]</strong> in workspace{' '}
            <strong>{currentWorkspace}</strong>.
          </div>
        )}

        {!isSearching &&
          results.map((res, idx) => (
            <div key={res.chunk_id || idx} className="search-result-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
                <div>
                  <span className="citation-pill" style={{ marginRight: '0.5rem' }}>
                    #{idx + 1}
                  </span>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: '0.95rem' }}>
                    {res.document_title}
                  </span>
                  <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginLeft: '0.5rem' }}>
                    Chunk #{res.chunk_index}
                  </span>
                </div>

                <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
                  <span className="score-badge" title="Normalized Weighted RRF Score">
                    RRF: {(res.score * 100).toFixed(1)}%
                  </span>
                  {res.vector_score !== null && (
                    <span
                      className="score-badge"
                      style={{ background: 'rgba(6, 182, 212, 0.15)', color: 'var(--accent-secondary)', borderColor: 'rgba(6, 182, 212, 0.35)' }}
                      title="Dense Cosine Similarity"
                    >
                      Vector: {res.vector_score.toFixed(3)}
                    </span>
                  )}
                  {res.keyword_score !== null && (
                    <span
                      className="score-badge"
                      style={{ background: 'rgba(16, 185, 129, 0.15)', color: 'var(--success)', borderColor: 'rgba(16, 185, 129, 0.35)' }}
                      title="Lexical Term Coverage"
                    >
                      Keyword: {res.keyword_score.toFixed(3)}
                    </span>
                  )}
                </div>
              </div>

              <div className="score-bar-track">
                <div className="score-bar-fill" style={{ width: `${Math.min(100, Math.round(res.score * 100))}%` }} />
              </div>

              <div style={{ color: 'var(--text-secondary)', fontSize: '0.88rem', lineHeight: 1.6, margin: '0.75rem 0', whiteSpace: 'pre-wrap' }}>
                {highlightQueryTerms(res.content, query)}
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                  {(res.acls || []).map((acl) => (
                    <span
                      key={acl}
                      className="badge"
                      style={{ background: 'rgba(99, 102, 241, 0.12)', color: 'var(--text-accent)', fontSize: '0.68rem' }}
                    >
                      {acl}
                    </span>
                  ))}
                </div>
                <button
                  type="button"
                  className="btn-icon"
                  style={{ color: 'var(--text-accent)', fontSize: '0.8rem' }}
                  onClick={() =>
                    onSelectCitation({
                      index: idx + 1,
                      document_id: res.document_id,
                      document_title: res.document_title,
                      snippet: res.content,
                      full_content: res.content,
                      score: res.score,
                      chunk_id: res.chunk_id,
                      uri: res.metadata?.uri,
                    })
                  }
                >
                  Inspect in Drawer →
                </button>
              </div>
            </div>
          ))}
      </div>
    </div>
  );
}

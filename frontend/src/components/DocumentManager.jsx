import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { api } from '../services/api';

const AVAILABLE_ACLS = ['engineering', 'product', 'legal', 'marketing', 'general', 'public'];

export default function DocumentManager({ currentWorkspace, onRefreshStats, onDocumentsChanged, notify }) {
  const [documents, setDocuments] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [uploadQueue, setUploadQueue] = useState([]); // { name, status: 'uploading' | 'done' | 'deduplicated' | 'error', error? }
  const [urlInput, setUrlInput] = useState('');
  const [ingestingUrl, setIngestingUrl] = useState(false);
  const [selectedAcls, setSelectedAcls] = useState(['engineering']);
  const [searchFilter, setSearchFilter] = useState('');
  const [aclFilter, setAclFilter] = useState('all');
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [inspectDoc, setInspectDoc] = useState(null);
  const [chunks, setChunks] = useState([]);
  const [loadingChunks, setLoadingChunks] = useState(false);
  const [chunkFilter, setChunkFilter] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);
  const fileInputRef = useRef(null);

  const loadDocuments = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await api.listDocuments(currentWorkspace);
      setDocuments(data);
    } catch (err) {
      notify?.(`Failed to load documents: ${err.message}`, 'error');
    } finally {
      setIsLoading(false);
    }
  }, [currentWorkspace, notify]);

  useEffect(() => {
    setConfirmDeleteId(null);
    loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    if (!inspectDoc) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setInspectDoc(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [inspectDoc]);

  const toggleAcl = (acl) => {
    setSelectedAcls((prev) => {
      if (prev.includes(acl)) {
        // Ensure at least one ACL stays selected
        return prev.length > 1 ? prev.filter((a) => a !== acl) : prev;
      }
      return [...prev, acl];
    });
  };

  const handleFileUpload = async (fileList) => {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    const initialQueue = files.map((f) => ({ name: f.name, status: 'uploading' }));
    setUploadQueue(initialQueue);

    let uploadedCount = 0;
    let dedupCount = 0;

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      try {
        const res = await api.uploadDocument(file, currentWorkspace, selectedAcls);
        if (res.deduplicated) {
          dedupCount += 1;
          setUploadQueue((prev) =>
            prev.map((item, idx) => (idx === i ? { ...item, status: 'deduplicated' } : item))
          );
        } else {
          uploadedCount += 1;
          setUploadQueue((prev) =>
            prev.map((item, idx) => (idx === i ? { ...item, status: 'done' } : item))
          );
        }
      } catch (err) {
        setUploadQueue((prev) =>
          prev.map((item, idx) =>
            idx === i ? { ...item, status: 'error', error: err.message } : item
          )
        );
        notify?.(`Upload failed for ${file.name}: ${err.message}`, 'error');
      }
    }

    if (uploadedCount > 0) {
      notify?.(`Indexed ${uploadedCount} document${uploadedCount > 1 ? 's' : ''} cleanly.`, 'success');
    }
    if (dedupCount > 0) {
      notify?.(`Skipped ${dedupCount} duplicate file${dedupCount > 1 ? 's' : ''} (matching SHA-256).`, 'info');
    }

    await loadDocuments();
    if (onRefreshStats) onRefreshStats();
    if (onDocumentsChanged) onDocumentsChanged();
    setTimeout(() => setUploadQueue([]), 4500);
  };

  const handleUrlIngest = async (e) => {
    e.preventDefault();
    const targetUrl = urlInput.trim();
    if (!targetUrl || ingestingUrl) return;
    setIngestingUrl(true);
    try {
      const res = await api.ingestUrl(targetUrl, currentWorkspace, selectedAcls);
      setUrlInput('');
      notify?.(
        res.deduplicated
          ? `URL content already indexed ("${res.title}").`
          : `Ingested "${res.title}" (${res.chunk_count} chunks).`,
        res.deduplicated ? 'info' : 'success'
      );
      await loadDocuments();
      if (onRefreshStats) onRefreshStats();
      if (onDocumentsChanged) onDocumentsChanged();
    } catch (err) {
      notify?.(`URL ingest failed: ${err.message}`, 'error');
    } finally {
      setIngestingUrl(false);
    }
  };

  const handleDelete = async (docId) => {
    try {
      await api.deleteDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      setConfirmDeleteId(null);
      notify?.('Document and its embeddings purged.', 'success');
      if (onRefreshStats) onRefreshStats();
      if (onDocumentsChanged) onDocumentsChanged();
    } catch (err) {
      notify?.(`Delete failed: ${err.message}`, 'error');
    }
  };

  const handleInspect = async (doc) => {
    setInspectDoc(doc);
    setChunks([]);
    setChunkFilter('');
    setLoadingChunks(true);
    try {
      const chunkData = await api.getDocumentChunks(doc.id);
      setChunks(chunkData);
    } catch (err) {
      notify?.(`Could not fetch chunks: ${err.message}`, 'error');
    } finally {
      setLoadingChunks(false);
    }
  };

  const filteredDocuments = useMemo(() => {
    const q = searchFilter.trim().toLowerCase();
    return documents.filter((doc) => {
      const matchesQuery = !q || doc.title.toLowerCase().includes(q);
      const matchesAcl = aclFilter === 'all' || (doc.acls || []).includes(aclFilter);
      return matchesQuery && matchesAcl;
    });
  }, [documents, searchFilter, aclFilter]);

  const filteredChunks = useMemo(() => {
    const q = chunkFilter.trim().toLowerCase();
    if (!q) return chunks;
    return chunks.filter((c) => c.content.toLowerCase().includes(q));
  }, [chunks, chunkFilter]);

  const formatBytes = (bytes) => {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  };

  const isUploading = uploadQueue.some((item) => item.status === 'uploading');

  return (
    <div className="page-container">
      <div className="page-header">
        <div>
          <h2 className="page-title">Knowledge Ingestion & Repository</h2>
          <p className="page-subtitle">
            Upload organizational documents to extract, chunk, embed, and index with permission-aware ACLs.
          </p>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem', alignItems: 'flex-end' }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            Assign Upload ACL Roles ({selectedAcls.join(', ')}):
          </span>
          <div className="chip-group">
            {AVAILABLE_ACLS.map((acl) => (
              <button
                key={acl}
                type="button"
                className={`role-chip ${selectedAcls.includes(acl) ? 'selected' : ''}`}
                onClick={() => toggleAcl(acl)}
              >
                {selectedAcls.includes(acl) ? '✓ ' : ''}
                {acl}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Drag & Drop Zone */}
      <div
        role="button"
        tabIndex={0}
        className={`upload-dropzone ${isDragOver ? 'dragover' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragOver(false);
          handleFileUpload(e.dataTransfer.files);
        }}
        onClick={() => fileInputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          style={{ display: 'none' }}
          accept=".pdf,.docx,.doc,.md,.markdown,.txt,.json"
          onChange={(e) => {
            handleFileUpload(e.target.files);
            e.target.value = '';
          }}
        />
        <div className="dropzone-icon">📥</div>
        <h3 style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-primary)' }}>
          {isUploading ? 'Extracting, Chunking & Vectorizing...' : 'Click or Drag Documents Here to Ingest'}
        </h3>
        <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginTop: '0.35rem' }}>
          Supports PDF, DOCX, Markdown, JSON, and TXT (SHA-256 deduplication & 512-token boundary chunking)
        </p>

        {uploadQueue.length > 0 && (
          <div
            style={{
              marginTop: '1rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.35rem',
              maxWidth: 480,
              marginInline: 'auto',
              textAlign: 'left',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            {uploadQueue.map((item, idx) => (
              <div
                key={`${item.name}-${idx}`}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '0.4rem 0.75rem',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-tertiary)',
                  fontSize: '0.8rem',
                }}
              >
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 280 }}>
                  {item.name}
                </span>
                <span
                  className={`badge ${
                    item.status === 'done'
                      ? 'badge-success'
                      : item.status === 'deduplicated'
                      ? 'badge-warning'
                      : item.status === 'error'
                      ? 'badge-danger'
                      : 'badge-model'
                  }`}
                >
                  {item.status === 'uploading'
                    ? 'Indexing...'
                    : item.status === 'deduplicated'
                    ? 'Duplicate Skipped'
                    : item.status === 'error'
                    ? 'Failed'
                    : 'Indexed'}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Compact URL Ingestion Bar */}
      <form className="url-ingest-bar" onSubmit={handleUrlIngest}>
        <input
          type="url"
          className="search-input"
          style={{ padding: '0.55rem 0.9rem', fontSize: '0.85rem' }}
          placeholder="Or ingest a public web page / docs URL (https://...)..."
          value={urlInput}
          onChange={(e) => setUrlInput(e.target.value)}
          disabled={ingestingUrl}
        />
        <button type="submit" className="btn-secondary" disabled={ingestingUrl || !urlInput.trim()}>
          {ingestingUrl ? 'Fetching...' : '🌐 Ingest URL'}
        </button>
      </form>

      {/* Document Inventory Table */}
      <div className="glass-panel" style={{ padding: '1.35rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 600 }}>
            Indexed Documents ({filteredDocuments.length}
            {filteredDocuments.length !== documents.length ? ` of ${documents.length}` : ''})
          </h3>

          <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <input
              type="text"
              className="workspace-select"
              style={{ minWidth: 200, cursor: 'text' }}
              placeholder="Filter by document title..."
              value={searchFilter}
              onChange={(e) => setSearchFilter(e.target.value)}
            />
            <select
              className="workspace-select"
              value={aclFilter}
              onChange={(e) => setAclFilter(e.target.value)}
              aria-label="Filter by ACL role"
            >
              <option value="all">All ACLs</option>
              {AVAILABLE_ACLS.map((acl) => (
                <option key={acl} value={acl}>
                  ACL: {acl}
                </option>
              ))}
            </select>
            <button type="button" className="btn-secondary" onClick={loadDocuments} disabled={isLoading}>
              {isLoading ? 'Loading...' : '↻ Refresh'}
            </button>
          </div>
        </div>

        {isLoading && documents.length === 0 ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', padding: '1rem 0' }}>
            <div className="skeleton" style={{ height: 42 }} />
            <div className="skeleton" style={{ height: 42 }} />
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            {documents.length === 0 ? (
              <>
                No documents indexed in workspace <strong>{currentWorkspace}</strong> yet. Drop files above to begin.
              </>
            ) : (
              <>No documents match your current filter.</>
            )}
          </div>
        ) : (
          <div className="table-scroll">
            <table className="doc-table">
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Type</th>
                  <th>Size</th>
                  <th>Chunks</th>
                  <th>ACL Roles</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredDocuments.map((doc) => (
                  <tr key={doc.id}>
                    <td style={{ fontWeight: 500, color: 'var(--text-primary)', maxWidth: 280, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={doc.title}>
                      {doc.title}
                    </td>
                    <td>
                      <span className="badge" style={{ background: 'var(--bg-tertiary)', color: 'var(--text-secondary)' }}>
                        {doc.mime_type.split('/').pop()}
                      </span>
                    </td>
                    <td>{formatBytes(doc.file_size_bytes)}</td>
                    <td>
                      <span style={{ fontWeight: 600, color: 'var(--text-accent)' }}>{doc.chunk_count}</span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                        {doc.acls?.map((acl) => (
                          <span
                            key={acl}
                            className="badge"
                            style={{ background: 'rgba(99, 102, 241, 0.15)', color: 'var(--text-accent)' }}
                          >
                            {acl}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td>
                      <span className={`badge ${doc.status === 'INDEXED' ? 'badge-success' : doc.status === 'FAILED' ? 'badge-danger' : 'badge-model'}`}>
                        {doc.status}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
                        <button
                          type="button"
                          className="btn-icon"
                          style={{ color: 'var(--text-accent)' }}
                          onClick={() => handleInspect(doc)}
                        >
                          Inspect Chunks
                        </button>

                        {confirmDeleteId === doc.id ? (
                          <>
                            <button
                              type="button"
                              className="btn-danger-ghost"
                              onClick={() => handleDelete(doc.id)}
                            >
                              Confirm
                            </button>
                            <button
                              type="button"
                              className="btn-icon"
                              onClick={() => setConfirmDeleteId(null)}
                            >
                              Cancel
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            className="btn-icon"
                            style={{ color: 'var(--danger)' }}
                            onClick={() => setConfirmDeleteId(doc.id)}
                          >
                            Delete
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Inspect Chunks Drawer */}
      {inspectDoc && (
        <div className="drawer-backdrop" onClick={() => setInspectDoc(null)} role="dialog" aria-modal="true" aria-label="Document Chunk Inspector">
          <div className="drawer" onClick={(e) => e.stopPropagation()} style={{ width: '580px' }}>
            <div className="drawer-header">
              <div style={{ minWidth: 0 }}>
                <h3 className="drawer-title" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {inspectDoc.title}
                </h3>
                <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  {loadingChunks ? 'Loading chunks...' : `${chunks.length} extracted chunks`}
                </span>
              </div>
              <button type="button" className="btn-icon" onClick={() => setInspectDoc(null)} aria-label="Close">
                ✕
              </button>
            </div>

            <input
              type="text"
              className="search-input"
              style={{ padding: '0.5rem 0.85rem', fontSize: '0.84rem' }}
              placeholder="Filter chunks by text..."
              value={chunkFilter}
              onChange={(e) => setChunkFilter(e.target.value)}
            />

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', overflowY: 'auto', flex: 1 }}>
              {loadingChunks ? (
                <>
                  <div className="skeleton" style={{ height: 90 }} />
                  <div className="skeleton" style={{ height: 90 }} />
                </>
              ) : filteredChunks.length === 0 ? (
                <div style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '2rem' }}>
                  No chunks match your filter.
                </div>
              ) : (
                filteredChunks.map((chk) => (
                  <div key={chk.id} className="chunk-card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                      <span style={{ fontWeight: 600, color: 'var(--text-accent)' }}>
                        Chunk #{chk.chunk_index}
                      </span>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        {chk.token_count} tokens
                      </span>
                    </div>
                    <div style={{ color: 'var(--text-primary)' }}>{chk.content}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

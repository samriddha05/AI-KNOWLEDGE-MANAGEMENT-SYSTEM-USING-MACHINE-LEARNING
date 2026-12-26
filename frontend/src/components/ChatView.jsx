import React, { useState, useRef, useEffect, useCallback, memo } from 'react';
import { api } from '../services/api';
import { renderMarkdownWithCitations } from '../utils/markdown';

const WELCOME_MESSAGE = {
  id: 'welcome',
  role: 'assistant',
  content:
    'Welcome to **Aegis Knowledge**. Ask any question to retrieve answers synthesized from verified organizational documents with inline clickable citations.',
  citations: [],
};

const ROLE_PRESETS = [
  { id: 'all', label: 'Engineering + General', roles: ['engineering', 'general', 'public'] },
  { id: 'admin', label: 'Admin (All ACLs)', roles: ['admin'] },
  { id: 'product', label: 'Product', roles: ['product', 'general', 'public'] },
  { id: 'legal', label: 'Legal & Compliance', roles: ['legal', 'general', 'public'] },
  { id: 'public', label: 'Public Only', roles: ['public'] },
];

const ChatMessageItem = memo(function ChatMessageItem({
  msg,
  previousQuery,
  feedbackRating,
  onSelectCitation,
  onFeedback,
}) {
  const [copied, setCopied] = useState(false);
  const [showNoteBox, setShowNoteBox] = useState(false);
  const [noteText, setNoteText] = useState('');

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(msg.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // ignore
    }
  };

  const submitDownvoteNote = async (e) => {
    e.preventDefault();
    await onFeedback(msg.id, previousQuery, -1, noteText.trim() || null);
    setShowNoteBox(false);
    setNoteText('');
  };

  return (
    <div className={`chat-message ${msg.role}`}>
      <div className="message-avatar" aria-hidden="true">
        {msg.role === 'user' ? 'U' : 'AI'}
      </div>

      <div className="message-content-wrap">
        <div className="message-bubble">
          {msg.role === 'assistant' && msg.lowConfidence && !msg.isStreaming && (
            <div className="low-confidence-banner">
              <span>⚠</span>
              <span>Low retrieval confidence — verify or refine your query against workspace documents.</span>
            </div>
          )}

          {msg.role === 'user' ? (
            msg.content
          ) : (
            <>
              {renderMarkdownWithCitations(msg.content, msg.citations, onSelectCitation)}
              {msg.isStreaming && <span className="streaming-cursor" />}
            </>
          )}

          {msg.citations && msg.citations.length > 0 && !msg.isStreaming && (
            <div className="citations-list">
              <span style={{ fontSize: '0.73rem', color: 'var(--text-muted)', display: 'block', width: '100%' }}>
                Verified Sources ({msg.citations.length})
              </span>
              {msg.citations.map((cit) => (
                <button
                  type="button"
                  key={`${cit.index}-${cit.chunk_id}`}
                  className="citation-source-card"
                  onClick={() => onSelectCitation(cit)}
                >
                  <span style={{ fontWeight: 600, color: 'var(--text-accent)' }}>[{cit.index}]</span>
                  <span style={{ maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {cit.document_title}
                  </span>
                  <span className="score-badge">{((cit.score || 0) * 100).toFixed(0)}%</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {msg.role === 'assistant' && msg.id !== 'welcome' && !msg.isStreaming && (
          <div className="feedback-actions">
            <button
              type="button"
              className={`btn-icon ${feedbackRating === 1 ? 'active-up' : ''}`}
              onClick={() => onFeedback(msg.id, previousQuery, 1)}
              title="Accurate and helpful"
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3" />
              </svg>
              Helpful
            </button>
            <button
              type="button"
              className={`btn-icon ${feedbackRating === -1 ? 'active-down' : ''}`}
              onClick={() => {
                onFeedback(msg.id, previousQuery, -1);
                setShowNoteBox(true);
              }}
              title="Inaccurate or missing citation"
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h3a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-3" />
              </svg>
              Needs work
            </button>
            <button type="button" className="btn-icon" onClick={handleCopy} title="Copy response">
              {copied ? '✓ Copied' : 'Copy'}
            </button>
          </div>
        )}

        {showNoteBox && (
          <form className="feedback-note-bar" onSubmit={submitDownvoteNote}>
            <input
              type="text"
              className="workspace-select"
              style={{ flex: 1, cursor: 'text', fontSize: '0.78rem' }}
              placeholder="Optional: what was missing or inaccurate?"
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
            />
            <button type="submit" className="btn-secondary" style={{ padding: '0.28rem 0.65rem', fontSize: '0.75rem' }}>
              Save
            </button>
            <button type="button" className="btn-icon" onClick={() => setShowNoteBox(false)}>
              ✕
            </button>
          </form>
        )}
      </div>
    </div>
  );
});

export default function ChatView({ currentWorkspace, docsVersion, onSelectCitation, onRefreshStats, notify }) {
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [workspaceDocs, setWorkspaceDocs] = useState([]);
  const [scopedDocId, setScopedDocId] = useState('all');
  const [loadingConvs, setLoadingConvs] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [rolePreset, setRolePreset] = useState('all');
  const [feedbackState, setFeedbackState] = useState({});

  const chatHistoryRef = useRef(null);
  const chatEndRef = useRef(null);
  const abortRef = useRef(null);
  const textareaRef = useRef(null);

  const activeRoles = ROLE_PRESETS.find((r) => r.id === rolePreset)?.roles || ['engineering', 'general', 'public'];

  const loadConversations = useCallback(async () => {
    setLoadingConvs(true);
    try {
      const list = await api.listConversations(currentWorkspace);
      setConversations(list);
    } catch {
      // ignore initial offline load
    } finally {
      setLoadingConvs(false);
    }
  }, [currentWorkspace]);

  useEffect(() => {
    api.listDocuments(currentWorkspace).then(setWorkspaceDocs).catch(() => setWorkspaceDocs([]));
  }, [currentWorkspace, docsVersion]);

  // Reset active chat when switching workspace
  useEffect(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setIsStreaming(false);
    setConversationId(null);
    setScopedDocId('all');
    setMessages([WELCOME_MESSAGE]);
    setFeedbackState({});
    loadConversations();
  }, [currentWorkspace, loadConversations]);

  const scrollToBottom = useCallback((instant = false) => {
    const el = chatHistoryRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (distanceFromBottom < 180 || instant) {
      chatEndRef.current?.scrollIntoView({ behavior: instant ? 'auto' : 'smooth' });
    }
  }, []);

  useEffect(() => {
    scrollToBottom(isStreaming);
  }, [messages, isStreaming, scrollToBottom]);

  // Auto-resize textarea cleanly
  useEffect(() => {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = `${Math.min(ta.scrollHeight, 150)}px`;
  }, [input]);

  const startNewChat = () => {
    if (abortRef.current) abortRef.current.abort();
    setIsStreaming(false);
    setConversationId(null);
    setMessages([WELCOME_MESSAGE]);
    setFeedbackState({});
  };

  const handleLoadConversation = async (convId) => {
    if (isStreaming) return;
    try {
      const detail = await api.getConversation(convId);
      setConversationId(detail.id);
      const loadedFeedback = {};
      const loadedMsgs = detail.messages.map((m) => {
        if (m.rating) loadedFeedback[m.id] = m.rating;
        return {
          id: m.id,
          role: m.role,
          content: m.content,
          citations: m.citations || [],
        };
      });
      setFeedbackState(loadedFeedback);
      setMessages(loadedMsgs.length > 0 ? loadedMsgs : [WELCOME_MESSAGE]);
    } catch (err) {
      notify?.(`Could not load conversation: ${err.message}`, 'error');
    }
  };

  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    try {
      await api.deleteConversation(convId);
      setConversations((prev) => prev.filter((c) => c.id !== convId));
      if (conversationId === convId) {
        startNewChat();
      }
      if (onRefreshStats) onRefreshStats();
    } catch (err) {
      notify?.(`Delete failed: ${err.message}`, 'error');
    }
  };

  const handleStopStreaming = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  };

  const handleSend = async (queryText = null) => {
    const textToSend = (queryText ?? input).trim();
    if (!textToSend || isStreaming) return;

    const userMessageId = `user-${Date.now()}`;
    let activeAssistantId = `asst-${Date.now()}`;

    // Build recent history (exclude welcome message)
    const historyPayload = messages
      .filter((m) => m.id !== 'welcome' && m.content)
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }));

    setMessages((prev) => [
      ...prev,
      { id: userMessageId, role: 'user', content: textToSend },
      {
        id: activeAssistantId,
        role: 'assistant',
        content: '',
        citations: [],
        isStreaming: true,
      },
    ]);
    if (!queryText) setInput('');
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    await api.streamChat({
      message: textToSend,
      conversationId,
      workspaceId: currentWorkspace,
      userRoles: activeRoles,
      history: historyPayload,
      documentIds: scopedDocId !== 'all' ? [scopedDocId] : null,
      signal: controller.signal,
      onMeta: (meta) => {
        if (meta?.conversation_id) {
          setConversationId(meta.conversation_id);
        }
        if (meta?.assistant_message_id) {
          const oldId = activeAssistantId;
          const serverId = meta.assistant_message_id;
          activeAssistantId = serverId;
          setMessages((prev) =>
            prev.map((m) => (m.id === oldId ? { ...m, id: serverId } : m))
          );
        }
      },
      onToken: (token) => {
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === activeAssistantId ? { ...msg, content: msg.content + token } : msg
          )
        );
      },
      onCitations: (citations, lowConfidence) => {
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === activeAssistantId
              ? { ...msg, citations: citations || [], lowConfidence }
              : msg
          )
        );
      },
      onDone: (doneMeta) => {
        abortRef.current = null;
        setIsStreaming(false);
        if (doneMeta?.conversation_id) {
          setConversationId(doneMeta.conversation_id);
        }
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === activeAssistantId
              ? { ...msg, isStreaming: false, content: msg.content || (doneMeta?.aborted ? '*Generation stopped.*' : '') }
              : msg
          )
        );
        loadConversations();
        if (onRefreshStats) onRefreshStats();
      },
      onError: (err) => {
        abortRef.current = null;
        setIsStreaming(false);
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === activeAssistantId
              ? {
                  ...msg,
                  content: msg.content || `Error generating response: ${err.message}`,
                  isStreaming: false,
                }
              : msg
          )
        );
        notify?.(`Chat request failed: ${err.message}`, 'error');
      },
    });
  };

  const handleFeedback = useCallback(async (messageId, query, rating, comment = null) => {
    try {
      setFeedbackState((prev) => ({ ...prev, [messageId]: rating }));
      await api.submitFeedback(messageId, query || 'Query', rating, comment);
      notify?.(comment ? 'Feedback note saved — thank you!' : 'Feedback recorded — thank you!', 'success');
      if (onRefreshStats) onRefreshStats();
    } catch (err) {
      notify?.(`Failed to submit feedback: ${err.message}`, 'error');
    }
  }, [notify, onRefreshStats]);

  const handleExportMarkdown = () => {
    const lines = [`# Aegis Knowledge Conversation (${currentWorkspace})\n`];
    messages
      .filter((m) => m.id !== 'welcome')
      .forEach((m) => {
        lines.push(`## ${m.role === 'user' ? 'User' : 'Assistant'}\n\n${m.content}\n`);
        if (m.citations && m.citations.length > 0) {
          lines.push('**Sources:**');
          m.citations.forEach((c) => {
            lines.push(`- [${c.index}] ${c.document_title} (${((c.score || 0) * 100).toFixed(0)}%)`);
          });
          lines.push('');
        }
      });
    const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aegis-chat-${currentWorkspace}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="chat-layout">
      {sidebarOpen && (
        <aside className="chat-sidebar" aria-label="Conversation history">
          <div className="chat-sidebar-header">
            <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-primary)' }}>
              Conversations
            </span>
            <button type="button" className="btn-primary" style={{ padding: '0.32rem 0.65rem', fontSize: '0.75rem' }} onClick={startNewChat}>
              + New Chat
            </button>
          </div>

          <div className="chat-sidebar-list">
            {loadingConvs && conversations.length === 0 ? (
              <div style={{ padding: '0.5rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <div className="skeleton" style={{ height: 36 }} />
                <div className="skeleton" style={{ height: 36 }} />
              </div>
            ) : conversations.length === 0 ? (
              <div style={{ padding: '1.25rem 0.75rem', textAlign: 'center', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                No saved conversations in <strong>{currentWorkspace}</strong> yet.
              </div>
            ) : (
              conversations.map((conv) => (
                <div
                  key={conv.id}
                  role="button"
                  tabIndex={0}
                  className={`conv-item ${conversationId === conv.id ? 'active' : ''}`}
                  onClick={() => handleLoadConversation(conv.id)}
                  onKeyDown={(e) => e.key === 'Enter' && handleLoadConversation(conv.id)}
                >
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div className="conv-item-title">{conv.title}</div>
                    <div className="conv-item-meta">{conv.message_count} messages</div>
                  </div>
                  <button
                    type="button"
                    className="btn-icon"
                    style={{ padding: '0.15rem 0.35rem', fontSize: '0.75rem' }}
                    onClick={(e) => handleDeleteConversation(e, conv.id)}
                    title="Delete conversation"
                    aria-label={`Delete ${conv.title}`}
                  >
                    ✕
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>
      )}

      <div className="chat-main">
        <div className="chat-topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <button
              type="button"
              className="btn-secondary"
              style={{ padding: '0.32rem 0.65rem', fontSize: '0.78rem' }}
              onClick={() => setSidebarOpen((v) => !v)}
            >
              {sidebarOpen ? '◧ Hide History' : '◧ History'}
            </button>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Workspace: <strong style={{ color: 'var(--text-primary)' }}>{currentWorkspace}</strong>
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            {workspaceDocs.length > 0 && (
              <select
                aria-label="Scope retrieval to document"
                className="workspace-select"
                style={{ maxWidth: 190 }}
                value={scopedDocId}
                onChange={(e) => setScopedDocId(e.target.value)}
              >
                <option value="all">Scope: All Docs ({workspaceDocs.length})</option>
                {workspaceDocs.map((d) => (
                  <option key={d.id} value={d.id}>
                    Doc: {d.title}
                  </option>
                ))}
              </select>
            )}

            <label htmlFor="chat-role-select" style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
              ACL:
            </label>
            <select
              id="chat-role-select"
              className="workspace-select"
              value={rolePreset}
              onChange={(e) => setRolePreset(e.target.value)}
            >
              {ROLE_PRESETS.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label}
                </option>
              ))}
            </select>

            {messages.length > 1 && (
              <button
                type="button"
                className="btn-secondary"
                style={{ padding: '0.32rem 0.65rem', fontSize: '0.76rem' }}
                onClick={handleExportMarkdown}
                title="Download conversation as Markdown"
              >
                ↓ Export .md
              </button>
            )}
          </div>
        </div>

        <div className="chat-history" ref={chatHistoryRef}>
          {messages.map((msg, i) => (
            <ChatMessageItem
              key={msg.id || i}
              msg={msg}
              previousQuery={messages[i - 1]?.content || ''}
              feedbackRating={feedbackState[msg.id]}
              onSelectCitation={onSelectCitation}
              onFeedback={handleFeedback}
            />
          ))}
          <div ref={chatEndRef} />
        </div>

        {messages.length <= 1 && (
          <div className="starter-prompts">
            <button
              type="button"
              className="starter-chip"
              onClick={() => handleSend('What is the system architecture of our RAG platform?')}
            >
              💡 System architecture
            </button>
            <button
              type="button"
              className="starter-chip"
              onClick={() => handleSend('How does permission-aware ACL search work?')}
            >
              🔒 Permission-aware ACL search
            </button>
            <button
              type="button"
              className="starter-chip"
              onClick={() => handleSend('Explain chunking and deduplication in the ingestion pipeline.')}
            >
              ⚡ Chunking & deduplication
            </button>
          </div>
        )}

        <div className="chat-input-container">
          <form
            className="chat-input-box"
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
          >
            <textarea
              ref={textareaRef}
              rows={1}
              className="chat-input"
              placeholder="Ask anything across your verified knowledge documents... (Enter to send, Shift+Enter for newline)"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              disabled={isStreaming}
            />
            {isStreaming ? (
              <button type="button" className="btn-danger-ghost" onClick={handleStopStreaming}>
                ■ Stop
              </button>
            ) : (
              <button type="submit" className="btn-primary" disabled={!input.trim()}>
                Ask AI
              </button>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}

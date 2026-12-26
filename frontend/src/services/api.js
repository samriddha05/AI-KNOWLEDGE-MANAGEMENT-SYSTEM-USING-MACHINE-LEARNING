const API_BASE = '/api/v1';

async function parseError(res, fallback) {
  try {
    const err = await res.json();
    return err.detail || fallback;
  } catch {
    return fallback;
  }
}

export const api = {
  // Health & Stats
  async getHealth() {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error('Health check failed');
    return res.json();
  },

  async getStats() {
    const res = await fetch(`${API_BASE}/stats`);
    if (!res.ok) throw new Error('Failed to fetch stats');
    return res.json();
  },

  // Workspaces
  async listWorkspaces() {
    const res = await fetch(`${API_BASE}/workspaces`);
    if (!res.ok) throw new Error('Failed to fetch workspaces');
    return res.json();
  },

  async createWorkspace(name, description = '') {
    const res = await fetch(`${API_BASE}/workspaces`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description }),
    });
    if (!res.ok) throw new Error(await parseError(res, 'Failed to create workspace'));
    return res.json();
  },

  // Documents
  async listDocuments(workspaceId = 'default') {
    const res = await fetch(`${API_BASE}/documents?workspace_id=${encodeURIComponent(workspaceId)}`);
    if (!res.ok) throw new Error(await parseError(res, 'Failed to fetch documents'));
    return res.json();
  },

  async uploadDocument(file, workspaceId = 'default', acls = ['general']) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('workspace_id', workspaceId);
    formData.append('acls', JSON.stringify(acls));

    const res = await fetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      throw new Error(await parseError(res, 'Upload failed'));
    }
    return res.json();
  },

  async deleteDocument(docId) {
    const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(docId)}`, {
      method: 'DELETE',
    });
    if (!res.ok) throw new Error(await parseError(res, 'Delete failed'));
    return true;
  },

  async getDocumentChunks(docId) {
    const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(docId)}/chunks`);
    if (!res.ok) throw new Error(await parseError(res, 'Failed to fetch chunks'));
    return res.json();
  },

  async getChunkContext(docId, chunkId) {
    const res = await fetch(
      `${API_BASE}/documents/${encodeURIComponent(docId)}/chunks/${encodeURIComponent(chunkId)}/context`
    );
    if (!res.ok) throw new Error(await parseError(res, 'Failed to fetch chunk context'));
    return res.json();
  },

  async ingestUrl(url, workspaceId = 'default', acls = ['general']) {
    const res = await fetch(`${API_BASE}/documents/ingest-url`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, workspace_id: workspaceId, acls }),
    });
    if (!res.ok) throw new Error(await parseError(res, 'URL ingestion failed'));
    return res.json();
  },

  // Hybrid Search
  async search(
    query,
    workspaceId = 'default',
    userRoles = ['engineering', 'general', 'public'],
    topK = 5,
    denseWeight = 0.5,
    signal = undefined,
    documentIds = null
  ) {
    const res = await fetch(`${API_BASE}/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal,
      body: JSON.stringify({
        query,
        workspace_id: workspaceId,
        user_roles: userRoles,
        top_k: topK,
        dense_weight: denseWeight,
        document_ids: documentIds && documentIds.length > 0 ? documentIds : null,
      }),
    });
    if (!res.ok) throw new Error(await parseError(res, 'Search failed'));
    return res.json();
  },

  // Conversations
  async listConversations(workspaceId = 'default') {
    const res = await fetch(`${API_BASE}/chat/conversations?workspace_id=${encodeURIComponent(workspaceId)}`);
    if (!res.ok) throw new Error(await parseError(res, 'Failed to load conversations'));
    return res.json();
  },

  async getConversation(conversationId) {
    const res = await fetch(`${API_BASE}/chat/conversations/${encodeURIComponent(conversationId)}`);
    if (!res.ok) throw new Error(await parseError(res, 'Failed to load conversation'));
    return res.json();
  },

  async deleteConversation(conversationId) {
    const res = await fetch(`${API_BASE}/chat/conversations/${encodeURIComponent(conversationId)}`, {
      method: 'DELETE',
    });
    if (!res.ok) throw new Error(await parseError(res, 'Failed to delete conversation'));
    return true;
  },

  // Chat Streaming via SSE
  async streamChat({
    message,
    conversationId,
    workspaceId = 'default',
    userRoles = ['engineering', 'general', 'public'],
    history = [],
    topK = 5,
    documentIds = null,
    signal,
    onMeta,
    onToken,
    onCitations,
    onDone,
    onError,
  }) {
    let finished = false;
    const finishOnce = (doneMeta) => {
      if (!finished) {
        finished = true;
        if (onDone) onDone(doneMeta);
      }
    };

    try {
      const response = await fetch(`${API_BASE}/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          message,
          conversation_id: conversationId,
          workspace_id: workspaceId,
          user_roles: userRoles,
          history,
          top_k: topK,
          document_ids: documentIds && documentIds.length > 0 ? documentIds : null,
        }),
      });

      if (!response.ok) {
        throw new Error(await parseError(response, `Chat API error (${response.status})`));
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      // Keep currentEvent outside the read loop so events split across chunks parse reliably
      let currentEvent = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed) {
            currentEvent = null;
            continue;
          }
          if (trimmed.startsWith('event:')) {
            currentEvent = trimmed.slice(6).trim();
          } else if (trimmed.startsWith('data:')) {
            const dataStr = trimmed.slice(5).trim();
            const evt = currentEvent || 'message';

            if (evt === 'meta') {
              try {
                const parsed = JSON.parse(dataStr);
                if (onMeta) onMeta(parsed);
              } catch {
                // ignore malformed meta
              }
            } else if (evt === 'token') {
              try {
                const parsed = JSON.parse(dataStr);
                if (onToken) onToken(parsed.token ?? '');
              } catch {
                if (onToken) onToken(dataStr);
              }
            } else if (evt === 'citations') {
              try {
                const parsed = JSON.parse(dataStr);
                if (onCitations) onCitations(parsed.citations || [], Boolean(parsed.low_confidence));
              } catch (e) {
                console.error('Failed to parse citations event', e);
              }
            } else if (evt === 'done') {
              let doneMeta = null;
              try {
                doneMeta = dataStr === '[DONE]' ? null : JSON.parse(dataStr);
              } catch {
                doneMeta = null;
              }
              finishOnce(doneMeta);
            } else if (evt === 'error') {
              let errMsg = 'Streaming error occurred';
              try {
                errMsg = JSON.parse(dataStr).error || errMsg;
              } catch {
                errMsg = dataStr || errMsg;
              }
              throw new Error(errMsg);
            }
          }
        }
      }

      finishOnce(null);
    } catch (err) {
      if (err?.name === 'AbortError') {
        finishOnce({ aborted: true });
        return;
      }
      if (onError) onError(err);
      else console.error('Streaming chat failed', err);
    }
  },

  // Feedback
  async submitFeedback(messageId, query, rating, comment = null) {
    const res = await fetch(`${API_BASE}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message_id: messageId,
        query,
        rating,
        comment,
      }),
    });
    if (!res.ok) throw new Error(await parseError(res, 'Feedback submission failed'));
    return res.json();
  },

  async getRecentFeedback(rating = null, limit = 10) {
    const params = new URLSearchParams({ limit: String(limit) });
    if (rating === 1 || rating === -1) params.set('rating', String(rating));
    const res = await fetch(`${API_BASE}/feedback/recent?${params.toString()}`);
    if (!res.ok) throw new Error(await parseError(res, 'Failed to fetch feedback'));
    return res.json();
  }
};

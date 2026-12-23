import type {
  ChatRequestPayload,
  ChatResponsePayload,
  Conversation,
  ConversationMessagesResponse,
  DocumentAskResponse,
  DocumentSummaryResponse,
  DocumentUploadResponse,
  ExplanationMode,
  FeedbackRating,
  HealthStatus,
  PdfDocument,
  PdfSummaryType,
  SupportedLanguage,
} from '../types/chat';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let code = 'request_failed';
    let message = `Request failed with status ${response.status}`;

    try {
      const data = await response.json();
      if (data?.detail) {
        if (typeof data.detail === 'string') {
          message = data.detail;
        } else if (typeof data.detail === 'object') {
          code = data.detail.code || code;
          message = data.detail.message || message;
        } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
          message = data.detail[0].msg;
        }
      }
    } catch {
      // Keep default status message when body isn't JSON
    }

    throw new ApiError(response.status, code, message);
  }

  return response.json() as Promise<T>;
}

export const chatApi = {
  getHealth(): Promise<HealthStatus> {
    return request<HealthStatus>('/health');
  },

  listConversations(query?: string): Promise<Conversation[]> {
    const qs = query && query.trim() ? `?q=${encodeURIComponent(query.trim())}` : '';
    return request<Conversation[]>(`/conversations${qs}`);
  },

  createConversation(title = 'New Chat'): Promise<Conversation> {
    return request<Conversation>('/conversations', {
      method: 'POST',
      body: JSON.stringify({ title }),
    });
  },

  getConversationMessages(conversationId: number): Promise<ConversationMessagesResponse> {
    return request<ConversationMessagesResponse>(`/conversations/${conversationId}/messages`);
  },

  deleteConversation(conversationId: number): Promise<{ deleted: boolean; conversation_id: number }> {
    return request(`/conversations/${conversationId}`, {
      method: 'DELETE',
    });
  },

  sendMessage(payload: ChatRequestPayload): Promise<ChatResponsePayload> {
    return request<ChatResponsePayload>('/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async sendMessageStream(
    payload: ChatRequestPayload,
    callbacks: {
      onDelta: (delta: string) => void;
      onDone: (res: ChatResponsePayload) => void;
    }
  ): Promise<void> {
    const response = await fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok || !response.body) {
      let code = 'request_failed';
      let message = `Request failed with status ${response.status}`;
      try {
        const data = await response.json();
        if (data?.detail?.message) {
          code = data.detail.code || code;
          message = data.detail.message;
        }
      } catch {
        // Ignore parse error
      }
      throw new ApiError(response.status, code, message);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const blocks = buffer.split('\n\n');
      buffer = blocks.pop() ?? '';

      for (const block of blocks) {
        if (!block.trim()) continue;
        let eventName = 'message';
        const dataLines: string[] = [];

        for (const line of block.split('\n')) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim());
          }
        }

        if (dataLines.length === 0) continue;
        const parsed = JSON.parse(dataLines.join('\n'));

        if (eventName === 'delta') {
          callbacks.onDelta(parsed.delta ?? '');
        } else if (eventName === 'done') {
          callbacks.onDone(parsed as ChatResponsePayload);
        } else if (eventName === 'error') {
          throw new ApiError(
            parsed.status_code || 500,
            parsed.code || 'stream_error',
            parsed.message || 'Streaming error'
          );
        }
      }
    }
  },

  submitFeedback(messageId: number, rating: FeedbackRating, comment?: string) {
    return request('/feedback', {
      method: 'POST',
      body: JSON.stringify({ message_id: messageId, rating, comment }),
    });
  },

  uploadPdf(
    file: File,
    conversationId?: number | null,
    onProgress?: (percent: number) => void
  ): Promise<DocumentUploadResponse> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${API_BASE}/documents/upload`);

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          onProgress(Math.min(95, Math.round((event.loaded / event.total) * 90)));
        }
      };

      xhr.onload = () => {
        onProgress?.(100);
        try {
          const data = JSON.parse(xhr.responseText);
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(data as DocumentUploadResponse);
            return;
          }
          const code = data?.detail?.code || 'upload_failed';
          const message =
            data?.detail?.message ||
            (typeof data?.detail === 'string' ? data.detail : `Upload failed (${xhr.status})`);
          reject(new ApiError(xhr.status, code, message));
        } catch {
          reject(new ApiError(xhr.status || 500, 'upload_failed', 'Failed to parse upload response.'));
        }
      };

      xhr.onerror = () => {
        reject(new ApiError(0, 'network_error', 'Network error while uploading PDF.'));
      };

      const formData = new FormData();
      formData.append('file', file);
      if (conversationId) {
        formData.append('conversation_id', String(conversationId));
      }
      xhr.send(formData);
    });
  },

  getConversationDocuments(conversationId: number): Promise<PdfDocument[]> {
    return request<PdfDocument[]>(`/conversations/${conversationId}/documents`);
  },

  getDocument(documentId: number): Promise<PdfDocument> {
    return request<PdfDocument>(`/documents/${documentId}`);
  },

  deleteDocument(documentId: number): Promise<{ deleted: boolean; document_id: number }> {
    return request(`/documents/${documentId}`, { method: 'DELETE' });
  },

  summarizeDocument(
    documentId: number,
    summaryType: PdfSummaryType,
    language: SupportedLanguage,
    conversationId?: number | null,
    forceRefresh = false
  ): Promise<DocumentSummaryResponse> {
    return request<DocumentSummaryResponse>(`/documents/${documentId}/summarize`, {
      method: 'POST',
      body: JSON.stringify({
        summary_type: summaryType,
        language,
        conversation_id: conversationId ?? null,
        force_refresh: forceRefresh,
      }),
    });
  },

  askDocument(
    documentId: number,
    question: string,
    mode: ExplanationMode,
    language: SupportedLanguage,
    conversationId?: number | null
  ): Promise<DocumentAskResponse> {
    return request<DocumentAskResponse>(`/documents/${documentId}/ask`, {
      method: 'POST',
      body: JSON.stringify({
        question,
        mode,
        language,
        conversation_id: conversationId ?? null,
      }),
    });
  },
};

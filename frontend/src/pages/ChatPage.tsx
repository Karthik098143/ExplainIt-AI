import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BrainCircuit, PanelLeftOpen, Plus, Sparkles } from 'lucide-react';
import { ChatInput } from '../components/ChatInput';
import { ChatWindow } from '../components/ChatWindow';
import { SettingsPanel } from '../components/SettingsPanel';
import { Sidebar } from '../components/Sidebar';
import { ToastContainer } from '../components/ToastContainer';
import { useTheme } from '../hooks/useTheme';
import { ApiError, chatApi } from '../services/api';
import { MAX_PDF_BYTES } from '../utils/constants';
import type {
  Conversation,
  ExplanationMode,
  FeedbackRating,
  HealthStatus,
  Message,
  PdfDocument,
  PdfSummaryType,
  SupportedLanguage,
  ToastItem,
  UserSettings,
  UtilityAction,
} from '../types/chat';

const SETTINGS_STORAGE_KEY = 'explainit_user_settings';
const ACTIVE_CONVERSATION_KEY = 'explainit_active_conversation_id';

const DEFAULT_SETTINGS: UserSettings = {
  defaultMode: 'simple',
  defaultLanguage: 'English',
  includeFollowUps: true,
  compactMessages: false,
};

export function ChatPage() {
  const { theme, toggleTheme } = useTheme();

  const [userSettings, setUserSettings] = useState<UserSettings>(() => {
    try {
      const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
      if (raw) {
        return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) };
      }
    } catch {
      // Fallback to defaults
    }
    return DEFAULT_SETTINGS;
  });

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<number | null>(() => {
    const saved = localStorage.getItem(ACTIVE_CONVERSATION_KEY);
    const parsed = saved ? Number(saved) : NaN;
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  });
  const [messages, setMessages] = useState<Message[]>([]);
  const [mode, setMode] = useState<ExplanationMode>(userSettings.defaultMode);
  const [language, setLanguage] = useState<SupportedLanguage>(userSettings.defaultLanguage);
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingConversation, setIsLoadingConversation] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true
  );
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [activeDocument, setActiveDocument] = useState<PdfDocument | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadingFileName, setUploadingFileName] = useState<string | null>(null);
  const [askPdfActive, setAskPdfActive] = useState(true);
  const [isSummaryPanelOpen, setIsSummaryPanelOpen] = useState(false);
  const [selectedSummaryType, setSelectedSummaryType] = useState<PdfSummaryType>('complete_report');
  const [isSummarizing, setIsSummarizing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const addToast = useCallback((type: ToastItem['type'], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, type, message }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const handleUpdateSettings = useCallback((next: UserSettings) => {
    setUserSettings(next);
    setMode(next.defaultMode);
    setLanguage(next.defaultLanguage);
    localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(next));
  }, []);

  const fetchConversations = useCallback(async () => {
    try {
      const list = await chatApi.listConversations();
      setConversations(list);
      return list;
    } catch {
      return [];
    }
  }, []);

  const loadConversationMessages = useCallback(
    async (convId: number) => {
      setIsLoadingConversation(true);
      setErrorBanner(null);
      try {
        const [res, docs] = await Promise.all([
          chatApi.getConversationMessages(convId),
          chatApi.getConversationDocuments(convId).catch(() => []),
        ]);
        setMessages(res.messages);
        setActiveConversationId(convId);
        localStorage.setItem(ACTIVE_CONVERSATION_KEY, String(convId));
        if (docs.length > 0) {
          setActiveDocument(docs[0]);
          setAskPdfActive(!docs[0].is_scanned);
          setIsSummaryPanelOpen(Object.keys(docs[0].summaries || {}).length > 0 || docs[0].is_scanned);
        } else {
          setActiveDocument(null);
          setIsSummaryPanelOpen(false);
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setActiveConversationId(null);
          setMessages([]);
          localStorage.removeItem(ACTIVE_CONVERSATION_KEY);
        } else {
          addToast('error', 'Failed to load conversation messages.');
        }
      } finally {
        setIsLoadingConversation(false);
      }
    },
    [addToast]
  );

  // Initial load: health, conversation list, and restore active conversation after refresh
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const healthData = await chatApi.getHealth();
        if (mounted) setHealth(healthData);
      } catch {
        // Backend may still be starting up
      }

      const list = await fetchConversations();
      if (!mounted) return;

      if (activeConversationId) {
        const exists = list.some((c) => c.id === activeConversationId);
        if (exists) {
          await loadConversationMessages(activeConversationId);
        } else {
          setActiveConversationId(null);
          localStorage.removeItem(ACTIVE_CONVERSATION_KEY);
        }
      }
    })();

    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const filteredConversations = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        (c.preview && c.preview.toLowerCase().includes(q))
    );
  }, [conversations, searchQuery]);

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeConversationId) || null,
    [conversations, activeConversationId]
  );

  const handleNewChat = useCallback(() => {
    setActiveConversationId(null);
    setMessages([]);
    setActiveDocument(null);
    setIsSummaryPanelOpen(false);
    setErrorBanner(null);
    localStorage.removeItem(ACTIVE_CONVERSATION_KEY);
    if (window.innerWidth < 1024) {
      setIsSidebarOpen(false);
    }
  }, []);

  const handleSelectConversation = useCallback(
    (id: number) => {
      loadConversationMessages(id);
      if (window.innerWidth < 1024) {
        setIsSidebarOpen(false);
      }
    },
    [loadConversationMessages]
  );

  const handleDeleteConversation = useCallback(
    async (id: number) => {
      try {
        await chatApi.deleteConversation(id);
        setConversations((prev) => prev.filter((c) => c.id !== id));
        if (activeConversationId === id) {
          setActiveConversationId(null);
          setMessages([]);
          setActiveDocument(null);
          setIsSummaryPanelOpen(false);
          localStorage.removeItem(ACTIVE_CONVERSATION_KEY);
        }
        addToast('success', 'Conversation deleted.');
      } catch (err) {
        const msg = err instanceof ApiError ? err.message : 'Could not delete conversation.';
        addToast('error', msg);
      }
    },
    [activeConversationId, addToast]
  );

  const upsertConversationInSidebar = useCallback((conv: Conversation) => {
    setConversations((prev) => [conv, ...prev.filter((c) => c.id !== conv.id)]);
  }, []);

  const handleGenerateSummary = useCallback(
    async (
      summaryType: PdfSummaryType,
      summaryLanguage: SupportedLanguage,
      forceRefresh = false,
      targetDoc?: PdfDocument
    ) => {
      const doc = targetDoc || activeDocument;
      if (!doc || doc.is_scanned) return;

      const cacheKey = `${summaryType}:${summaryLanguage}`;
      if (!forceRefresh && doc.summaries[cacheKey]) {
        setSelectedSummaryType(summaryType);
        setIsSummaryPanelOpen(true);
        return;
      }

      setIsSummarizing(true);
      setIsSummaryPanelOpen(true);
      setErrorBanner(null);
      try {
        const res = await chatApi.summarizeDocument(
          doc.id,
          summaryType,
          summaryLanguage,
          doc.conversation_id,
          forceRefresh
        );
        setActiveDocument((prev) =>
          prev && prev.id === doc.id
            ? {
                ...prev,
                summaries: { ...prev.summaries, [cacheKey]: res.content },
                summary_stats: res.summary_stats
                  ? { ...(prev.summary_stats || {}), [cacheKey]: res.summary_stats }
                  : prev.summary_stats || {},
              }
            : prev
        );
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to summarize PDF document.';
        setErrorBanner(message);
        addToast('error', message);
      } finally {
        setIsSummarizing(false);
      }
    },
    [activeDocument, addToast]
  );

  const handleUploadPdf = useCallback(
    async (file: File) => {
      if (!file.name.toLowerCase().endsWith('.pdf')) {
        addToast('error', 'Only PDF (.pdf) files are supported.');
        return;
      }
      if (file.size === 0) {
        addToast('error', 'The selected PDF file is empty.');
        return;
      }
      if (file.size > MAX_PDF_BYTES) {
        addToast('error', 'PDF exceeds the 20 MB maximum size limit.');
        return;
      }

      setErrorBanner(null);
      setUploadingFileName(file.name);
      setUploadProgress(5);

      try {
        const res = await chatApi.uploadPdf(file, activeConversationId, (pct) => {
          setUploadProgress(pct);
        });
        setActiveDocument(res.document);
        setActiveConversationId(res.conversation.id);
        localStorage.setItem(ACTIVE_CONVERSATION_KEY, String(res.conversation.id));
        upsertConversationInSidebar(res.conversation);
        setAskPdfActive(!res.document.is_scanned);
        setIsSummaryPanelOpen(true);

        if (res.document.is_scanned) {
          addToast(
            'info',
            'Scanned PDF detected. OCR is required before summarizing or asking questions.'
          );
        } else if (res.document.status === 'partial') {
          addToast(
            'info',
            `Uploaded "${res.document.original_filename}" with warnings: some pages need OCR or failed.`
          );
        } else {
          addToast('success', `Uploaded "${res.document.original_filename}" (${res.document.page_count}/${res.document.page_count} pages extracted).`);
        }
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to upload PDF document.';
        setErrorBanner(message);
        addToast('error', message);
      } finally {
        setUploadProgress(null);
        setUploadingFileName(null);
        if (fileInputRef.current) {
          fileInputRef.current.value = '';
        }
      }
    },
    [activeConversationId, addToast, upsertConversationInSidebar]
  );

  const handleRemoveDocument = useCallback(async () => {
    if (!activeDocument) return;
    try {
      await chatApi.deleteDocument(activeDocument.id);
      setActiveDocument(null);
      setIsSummaryPanelOpen(false);
      addToast('success', 'PDF document removed.');
    } catch (err) {
      const message = err instanceof ApiError ? err.message : 'Could not remove PDF.';
      addToast('error', message);
    }
  }, [activeDocument, addToast]);

  const handleSendMessage = useCallback(
    async (rawText: string, action: UtilityAction | null = null) => {
      const cleaned = rawText.trim();
      if (!cleaned) {
        addToast('error', 'Please enter a non-empty message.');
        return;
      }

      setErrorBanner(null);
      setIsLoading(true);

      const tempUserId = -Date.now();
      const tempAssistantId = tempUserId - 1;
      const optimisticUser: Message = {
        id: tempUserId,
        conversation_id: activeConversationId ?? 0,
        role: 'user',
        content: cleaned,
        mode,
        language,
        follow_ups: [],
        feedback_rating: null,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimisticUser]);

      if (activeDocument && askPdfActive && !activeDocument.is_scanned) {
        try {
          const res = await chatApi.askDocument(
            activeDocument.id,
            cleaned,
            mode,
            language,
            activeDocument.conversation_id
          );
          setActiveConversationId(res.conversation.id);
          localStorage.setItem(ACTIVE_CONVERSATION_KEY, String(res.conversation.id));
          setMessages((prev) => [
            ...prev.filter((m) => m.id !== tempUserId),
            res.user_message,
            res.assistant_message,
          ]);
          upsertConversationInSidebar(res.conversation);
        } catch (err) {
          setMessages((prev) => prev.filter((m) => m.id !== tempUserId));
          const message =
            err instanceof ApiError
              ? err.message
              : 'Failed to answer question from the PDF.';
          setErrorBanner(message);
          addToast('error', message);
        } finally {
          setIsLoading(false);
        }
        return;
      }

      let streamStarted = false;

      try {
        await chatApi.sendMessageStream(
          {
            conversation_id: activeConversationId,
            message: cleaned,
            mode,
            language,
            action,
            include_follow_ups: userSettings.includeFollowUps,
          },
          {
            onDelta: (delta) => {
              if (!delta) return;
              if (!streamStarted) {
                streamStarted = true;
                setIsLoading(false);
                const streamingAssistant: Message = {
                  id: tempAssistantId,
                  conversation_id: activeConversationId ?? 0,
                  role: 'assistant',
                  content: delta,
                  mode,
                  language,
                  follow_ups: [],
                  feedback_rating: null,
                  created_at: new Date().toISOString(),
                };
                setMessages((prev) => [...prev, streamingAssistant]);
              } else {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === tempAssistantId ? { ...m, content: m.content + delta } : m
                  )
                );
              }
            },
            onDone: (res) => {
              setActiveConversationId(res.conversation.id);
              localStorage.setItem(ACTIVE_CONVERSATION_KEY, String(res.conversation.id));
              setMessages((prev) => [
                ...prev.filter((m) => m.id !== tempUserId && m.id !== tempAssistantId),
                res.user_message,
                res.assistant_message,
              ]);
              upsertConversationInSidebar(res.conversation);
            },
          }
        );
      } catch (err) {
        setMessages((prev) =>
          prev.filter((m) => m.id !== tempUserId && m.id !== tempAssistantId)
        );
        const message =
          err instanceof ApiError
            ? err.message
            : 'Unable to reach ExplainIt AI backend. Please verify the server is running.';
        setErrorBanner(message);
        addToast('error', message);
      } finally {
        setIsLoading(false);
      }
    },
    [
      activeConversationId,
      activeDocument,
      addToast,
      askPdfActive,
      language,
      mode,
      upsertConversationInSidebar,
      userSettings.includeFollowUps,
    ]
  );

  const handleRegenerate = useCallback(
    async (targetMessageId: number) => {
      if (!activeConversationId || isLoading) return;
      setErrorBanner(null);
      setIsLoading(true);

      const tempAssistantId = -Date.now();
      let streamStarted = false;

      try {
        await chatApi.sendMessageStream(
          {
            conversation_id: activeConversationId,
            message: 'Regenerate previous explanation',
            mode,
            language,
            regenerate: true,
            target_message_id: targetMessageId,
            include_follow_ups: userSettings.includeFollowUps,
          },
          {
            onDelta: (delta) => {
              if (!delta) return;
              if (!streamStarted) {
                streamStarted = true;
                setIsLoading(false);
                const streamingAssistant: Message = {
                  id: tempAssistantId,
                  conversation_id: activeConversationId,
                  role: 'assistant',
                  content: delta,
                  mode,
                  language,
                  follow_ups: [],
                  feedback_rating: null,
                  created_at: new Date().toISOString(),
                };
                setMessages((prev) => [
                  ...prev.filter((m) => m.id !== targetMessageId),
                  streamingAssistant,
                ]);
              } else {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === tempAssistantId ? { ...m, content: m.content + delta } : m
                  )
                );
              }
            },
            onDone: (res) => {
              setMessages((prev) => [
                ...prev.filter((m) => m.id !== targetMessageId && m.id !== tempAssistantId),
                res.assistant_message,
              ]);
              upsertConversationInSidebar(res.conversation);
              addToast('success', 'Response regenerated.');
            },
          }
        );
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to regenerate response.';
        setErrorBanner(message);
        addToast('error', message);
      } finally {
        setIsLoading(false);
      }
    },
    [
      activeConversationId,
      addToast,
      isLoading,
      language,
      mode,
      upsertConversationInSidebar,
      userSettings.includeFollowUps,
    ]
  );

  const handleCopy = useCallback(
    async (content: string) => {
      try {
        await navigator.clipboard.writeText(content);
        addToast('success', 'Response copied to clipboard.');
      } catch {
        addToast('error', 'Clipboard permission denied.');
      }
    },
    [addToast]
  );

  const handleFeedback = useCallback(
    async (messageId: number, rating: FeedbackRating) => {
      try {
        await chatApi.submitFeedback(messageId, rating);
        setMessages((prev) =>
          prev.map((m) => (m.id === messageId ? { ...m, feedback_rating: rating } : m))
        );
        addToast(
          'success',
          rating === 'helpful' ? 'Thanks for the positive feedback!' : 'Feedback recorded.'
        );
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Could not save feedback.';
        addToast('error', message);
      }
    },
    [addToast]
  );

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[var(--bg-main)] text-[var(--text-main)]">
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />

      <Sidebar
        conversations={filteredConversations}
        activeConversationId={activeConversationId}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onNewChat={handleNewChat}
        onSelectConversation={handleSelectConversation}
        onDeleteConversation={handleDeleteConversation}
        onOpenSettings={() => setIsSettingsOpen(true)}
        theme={theme}
        onToggleTheme={toggleTheme}
        isOpen={isSidebarOpen}
        onCloseMobile={() => setIsSidebarOpen(false)}
      />

      <main className="flex-1 flex flex-col min-w-0 h-full">
        {/* Top Header */}
        <header className="flex items-center justify-between gap-3 px-4 py-3 border-b border-[var(--border-color)] bg-[var(--bg-main)]">
          <div className="flex items-center gap-2.5 min-w-0">
            {!isSidebarOpen && (
              <button
                type="button"
                onClick={() => setIsSidebarOpen(true)}
                aria-label="Open sidebar"
                className="hidden lg:inline-flex p-2 rounded-xl border border-[var(--border-color)] text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
              >
                <PanelLeftOpen className="w-4 h-4" />
              </button>
            )}
            <button
              type="button"
              onClick={() => setIsSidebarOpen(true)}
              aria-label="Open menu"
              className="p-2 rounded-xl border border-[var(--border-color)] text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer lg:hidden"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-2 min-w-0">
              <BrainCircuit className="w-5 h-5 text-[#8B5CF6] shrink-0 lg:hidden" />
              <h2 className="text-sm sm:text-base font-semibold truncate text-[var(--text-main)]">
                {activeConversation ? activeConversation.title : 'ExplainIt AI'}
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span
              title={
                health?.ai_configured
                  ? `Connected to Gemini (${health.model})`
                  : 'Gemini API key missing in backend/.env'
              }
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
                health?.ai_configured
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400'
                  : 'border-amber-500/30 bg-amber-500/10 text-amber-400'
              }`}
            >
              <Sparkles className="w-3 h-3" />
              <span>{health?.model || 'Gemini'}</span>
            </span>

            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border border-[var(--border-color)] bg-[var(--bg-card)] hover:bg-[var(--bg-card-hover)] text-[var(--text-main)] transition-colors cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5 text-[#8B5CF6]" />
              <span className="hidden sm:inline">New Chat</span>
            </button>
          </div>
        </header>

        {/* Hidden PDF File Input */}
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleUploadPdf(file);
          }}
        />

        {/* Messages or Welcome */}
        <ChatWindow
          messages={messages}
          isLoading={isLoading}
          isLoadingConversation={isLoadingConversation}
          errorBanner={errorBanner}
          selectedMode={mode}
          selectedLanguage={language}
          compactMessages={userSettings.compactMessages}
          activeDocument={activeDocument}
          isSummaryPanelOpen={isSummaryPanelOpen}
          selectedSummaryType={selectedSummaryType}
          isSummarizing={isSummarizing}
          onSelectMode={setMode}
          onSelectLanguage={setLanguage}
          onSelectPrompt={(prompt, action) => handleSendMessage(prompt, action ?? null)}
          onCopy={handleCopy}
          onRegenerate={handleRegenerate}
          onFeedback={handleFeedback}
          onDismissError={() => setErrorBanner(null)}
          onUploadPdfClick={() => fileInputRef.current?.click()}
          onDropPdfFile={handleUploadPdf}
          onSelectSummaryType={setSelectedSummaryType}
          onGenerateSummary={handleGenerateSummary}
          onCloseSummaryPanel={() => setIsSummaryPanelOpen(false)}
        />

        {/* Composer */}
        <ChatInput
          mode={mode}
          language={language}
          activeDocument={activeDocument}
          uploadProgress={uploadProgress}
          uploadingFileName={uploadingFileName}
          askPdfActive={askPdfActive}
          isSummarizing={isSummarizing}
          onModeChange={setMode}
          onLanguageChange={setLanguage}
          onSend={(msg, action) => handleSendMessage(msg, action ?? null)}
          onUploadPdfClick={() => fileInputRef.current?.click()}
          onDropPdfFile={handleUploadPdf}
          onToggleAskPdf={() => setAskPdfActive((prev) => !prev)}
          onOpenSummaryPanel={() => {
            setIsSummaryPanelOpen(true);
            if (activeDocument && !activeDocument.is_scanned && !activeDocument.summaries[`${selectedSummaryType}:${language}`]) {
              handleGenerateSummary(selectedSummaryType, language);
            }
          }}
          onRemoveDocument={handleRemoveDocument}
          onToast={addToast}
          disabled={isLoading}
        />
      </main>

      <SettingsPanel
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        settings={userSettings}
        onUpdateSettings={handleUpdateSettings}
        health={health}
      />
    </div>
  );
}

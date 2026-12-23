import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, FileUp, Sparkles } from 'lucide-react';
import type {
  ExplanationMode,
  FeedbackRating,
  Message,
  PdfDocument,
  PdfSummaryType,
  SupportedLanguage,
  UtilityAction,
} from '../types/chat';
import { LoadingIndicator } from './LoadingIndicator';
import { MessageBubble } from './MessageBubble';
import { PdfSummaryPanel } from './PdfSummaryPanel';
import { WelcomeScreen } from './WelcomeScreen';

interface ChatWindowProps {
  messages: Message[];
  isLoading: boolean;
  isLoadingConversation: boolean;
  errorBanner: string | null;
  selectedMode: ExplanationMode;
  selectedLanguage: SupportedLanguage;
  compactMessages: boolean;
  activeDocument: PdfDocument | null;
  isSummaryPanelOpen: boolean;
  selectedSummaryType: PdfSummaryType;
  isSummarizing: boolean;
  onSelectMode: (mode: ExplanationMode) => void;
  onSelectLanguage: (language: SupportedLanguage) => void;
  onSelectPrompt: (prompt: string, action?: UtilityAction) => void;
  onCopy: (content: string) => void;
  onRegenerate: (messageId: number) => void;
  onFeedback: (messageId: number, rating: FeedbackRating) => void;
  onDismissError: () => void;
  onUploadPdfClick: () => void;
  onDropPdfFile: (file: File) => void;
  onSelectSummaryType: (type: PdfSummaryType) => void;
  onGenerateSummary: (type: PdfSummaryType, language: SupportedLanguage, forceRefresh?: boolean) => void;
  onCloseSummaryPanel: () => void;
}

const PDF_QUICK_QUESTIONS = [
  'What are the important topics in this PDF?',
  'Explain the main concept from page 1 in simple words.',
  'Generate 10 important questions and answers from this document.',
  'Give me a short summary of the first major section.',
];

export function ChatWindow({
  messages,
  isLoading,
  isLoadingConversation,
  errorBanner,
  selectedMode,
  selectedLanguage,
  compactMessages,
  activeDocument,
  isSummaryPanelOpen,
  selectedSummaryType,
  isSummarizing,
  onSelectMode,
  onSelectLanguage,
  onSelectPrompt,
  onCopy,
  onRegenerate,
  onFeedback,
  onDismissError,
  onUploadPdfClick,
  onDropPdfFile,
  onSelectSummaryType,
  onGenerateSummary,
  onCloseSummaryPanel,
}: ChatWindowProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const [isDraggingOver, setIsDraggingOver] = useState(false);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isLoading]);

  return (
    <div
      className="relative flex-1 overflow-y-auto"
      onDragOver={(e) => {
        e.preventDefault();
        if (!isDraggingOver) setIsDraggingOver(true);
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setIsDraggingOver(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setIsDraggingOver(false);
        const file = e.dataTransfer.files?.[0];
        if (file) onDropPdfFile(file);
      }}
    >
      {isDraggingOver && (
        <div className="fixed inset-0 z-40 pointer-events-none flex items-center justify-center bg-[#0B1020]/70 backdrop-blur-xs">
          <div className="p-8 rounded-3xl border-2 border-dashed border-[#8B5CF6] bg-[var(--bg-sidebar)] text-center shadow-2xl">
            <FileUp className="w-10 h-10 text-[#8B5CF6] mx-auto mb-3" />
            <div className="text-base font-semibold text-[var(--text-main)]">
              Drop your PDF here
            </div>
            <div className="text-xs text-[var(--text-subtle)] mt-1">
              ExplainIt AI will extract pages, chapters &amp; prepare AI summaries
            </div>
          </div>
        </div>
      )}

      {errorBanner && (
        <div className="max-w-3xl mx-auto px-4 pt-4">
          <div className="flex items-start justify-between gap-3 p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <span>{errorBanner}</span>
            </div>
            <button
              type="button"
              onClick={onDismissError}
              className="text-xs font-medium underline hover:no-underline cursor-pointer shrink-0"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {activeDocument && isSummaryPanelOpen && (
        <PdfSummaryPanel
          document={activeDocument}
          isOpen={isSummaryPanelOpen}
          selectedSummaryType={selectedSummaryType}
          selectedLanguage={selectedLanguage}
          isLoading={isSummarizing}
          onSelectSummaryType={onSelectSummaryType}
          onSelectLanguage={onSelectLanguage}
          onGenerateSummary={onGenerateSummary}
          onAskChapter={(title, page) =>
            onSelectPrompt(`Give me a clear summary of "${title}" starting on page ${page}.`)
          }
          onCopySummary={onCopy}
          onClose={onCloseSummaryPanel}
        />
      )}

      {isLoadingConversation ? (
        <div className="flex items-center justify-center h-full">
          <LoadingIndicator label="Loading conversation history..." />
        </div>
      ) : messages.length === 0 && !activeDocument ? (
        <WelcomeScreen
          onSelectPrompt={(prompt) => onSelectPrompt(prompt)}
          selectedMode={selectedMode}
          onSelectMode={onSelectMode}
          onUploadPdfClick={onUploadPdfClick}
          onDropPdfFile={onDropPdfFile}
        />
      ) : messages.length === 0 && activeDocument ? (
        <div className="max-w-3xl mx-auto px-4 py-6 space-y-4">
          {!activeDocument.is_scanned && (
            <div className="p-4 rounded-2xl border border-[var(--border-color)] bg-[var(--bg-card)] space-y-3">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-subtle)]">
                <Sparkles className="w-3.5 h-3.5 text-[#8B5CF6]" />
                <span>Ask questions about {activeDocument.original_filename}</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {PDF_QUICK_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={isLoading}
                    onClick={() => onSelectPrompt(q)}
                    className="p-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-main)] hover:border-[#8B5CF6]/50 text-left text-xs font-medium text-[var(--text-main)] transition-colors cursor-pointer"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="py-4">
          {messages.map((msg) => (
            <MessageBubble
              key={msg.id}
              message={msg}
              compact={compactMessages}
              onCopy={onCopy}
              onRegenerate={onRegenerate}
              onQuickFollowUp={(q, action) => onSelectPrompt(q, action)}
              onFeedback={onFeedback}
              disabled={isLoading}
            />
          ))}
          {isLoading && <LoadingIndicator />}
          <div ref={bottomRef} />
        </div>
      )}
    </div>
  );
}

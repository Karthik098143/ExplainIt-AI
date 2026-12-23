import { useEffect, useRef, useState } from 'react';
import { FileUp, Mic, MicOff, Send, Wand2 } from 'lucide-react';
import type { ExplanationMode, PdfDocument, SupportedLanguage, UtilityAction } from '../types/chat';
import { UTILITY_TOOLS } from '../utils/constants';
import { useSpeechRecognition } from '../hooks/useSpeechRecognition';
import { LanguageSelector } from './LanguageSelector';
import { ModeSelector } from './ModeSelector';
import { PdfAttachmentBar } from './PdfAttachmentBar';

interface ChatInputProps {
  mode: ExplanationMode;
  language: SupportedLanguage;
  activeDocument: PdfDocument | null;
  uploadProgress: number | null;
  uploadingFileName: string | null;
  askPdfActive: boolean;
  isSummarizing: boolean;
  onModeChange: (mode: ExplanationMode) => void;
  onLanguageChange: (language: SupportedLanguage) => void;
  onSend: (message: string, action?: UtilityAction | null) => void;
  onUploadPdfClick: () => void;
  onDropPdfFile: (file: File) => void;
  onToggleAskPdf: () => void;
  onOpenSummaryPanel: () => void;
  onRemoveDocument: () => void;
  onToast: (type: 'success' | 'error' | 'info', message: string) => void;
  disabled?: boolean;
}

export function ChatInput({
  mode,
  language,
  activeDocument,
  uploadProgress,
  uploadingFileName,
  askPdfActive,
  isSummarizing,
  onModeChange,
  onLanguageChange,
  onSend,
  onUploadPdfClick,
  onDropPdfFile,
  onToggleAskPdf,
  onOpenSummaryPanel,
  onRemoveDocument,
  onToast,
  disabled,
}: ChatInputProps) {
  const [text, setText] = useState('');
  const [activeAction, setActiveAction] = useState<UtilityAction | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const { isListening, isSupported, toggleListening } = useSpeechRecognition(
    language,
    (transcript) => {
      setText((prev) => (prev ? `${prev} ${transcript}` : transcript));
      textareaRef.current?.focus();
    },
    () => {
      onToast(
        'info',
        'Voice input is not supported in this browser. Please type your question instead.'
      );
    }
  );

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [text]);

  const handleSubmit = () => {
    const trimmed = text.trim();
    if (!trimmed) {
      onToast('error', 'Please enter a question or text before sending.');
      return;
    }
    if (disabled) return;

    onSend(trimmed, activeAction);
    setText('');
    setActiveAction(null);
  };

  const handleSelectTool = (action: UtilityAction) => {
    if (activeAction === action) {
      setActiveAction(null);
      return;
    }
    setActiveAction(action);
    const tool = UTILITY_TOOLS.find((t) => t.action === action);
    if (tool && !text.trim()) {
      textareaRef.current?.focus();
    }
  };

  const activeTool = UTILITY_TOOLS.find((t) => t.action === activeAction);

  return (
    <div
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault();
        const file = e.dataTransfer.files?.[0];
        if (file) onDropPdfFile(file);
      }}
      className="border-t border-[var(--border-color)] bg-[var(--bg-main)]/95 backdrop-blur-sm px-3 sm:px-6 py-3"
    >
      <div className="max-w-3xl mx-auto space-y-2.5">
        <PdfAttachmentBar
          document={activeDocument}
          uploadProgress={uploadProgress}
          uploadingFileName={uploadingFileName}
          askPdfActive={askPdfActive}
          isSummarizing={isSummarizing}
          onToggleAskPdf={onToggleAskPdf}
          onOpenSummaryPanel={onOpenSummaryPanel}
          onRemoveDocument={onRemoveDocument}
        />

        {/* Mode & Language Controls */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <ModeSelector selectedMode={mode} onChange={onModeChange} disabled={disabled} />
          <LanguageSelector
            selectedLanguage={language}
            onChange={onLanguageChange}
            disabled={disabled}
          />
        </div>

        {/* Quick AI Utility Tools */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--text-subtle)] mr-1">
            <Wand2 className="w-3 h-3 text-[#8B5CF6]" />
            AI Tools:
          </span>
          {UTILITY_TOOLS.map((tool) => {
            const selected = activeAction === tool.action;
            return (
              <button
                key={tool.action}
                type="button"
                disabled={disabled}
                onClick={() => handleSelectTool(tool.action)}
                className={`px-2 py-0.5 rounded-md text-[11px] font-medium transition-colors cursor-pointer border ${
                  selected
                    ? 'bg-[#6366F1]/20 text-[#8B5CF6] border-[#6366F1]/50'
                    : 'bg-transparent text-[var(--text-subtle)] border-[var(--border-color)] hover:text-[var(--text-main)]'
                }`}
              >
                {tool.label}
              </button>
            );
          })}
        </div>

        {/* Input Box */}
        <div className="flex items-end gap-2 p-2 rounded-2xl bg-[var(--bg-input)] border border-[var(--border-color)] focus-within:border-[#8B5CF6] shadow-sm transition-colors">
          <button
            type="button"
            onClick={onUploadPdfClick}
            disabled={disabled || uploadProgress !== null}
            title="Upload PDF document"
            aria-label="Upload PDF document"
            className="p-2.5 rounded-xl text-[var(--text-subtle)] hover:text-[#8B5CF6] hover:bg-[var(--bg-card-hover)] transition-colors cursor-pointer disabled:opacity-45 shrink-0"
          >
            <FileUp className="w-4 h-4" />
          </button>

          <textarea
            ref={textareaRef}
            rows={1}
            value={text}
            disabled={disabled}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSubmit();
              }
            }}
            placeholder={
              activeDocument && askPdfActive && !activeDocument.is_scanned
                ? `Ask a question about ${activeDocument.original_filename}...`
                : activeTool
                  ? activeTool.placeholder
                  : 'Ask ExplainIt AI anything or drop a PDF... (Enter to send)'
            }
            aria-label="Message input"
            className="flex-1 resize-none bg-transparent px-2 py-1.5 text-sm sm:text-[15px] text-[var(--text-main)] placeholder:text-[var(--text-subtle)] outline-none max-h-44 leading-relaxed"
          />

          <button
            type="button"
            onClick={toggleListening}
            disabled={disabled}
            title={
              isSupported
                ? isListening
                  ? 'Stop voice input'
                  : `Voice input (${language})`
                : 'Voice input unavailable in this browser'
            }
            aria-label={isListening ? 'Stop voice input' : 'Start voice input'}
            className={`p-2.5 rounded-xl transition-colors cursor-pointer shrink-0 ${
              isListening
                ? 'bg-rose-500 text-white animate-pulse'
                : 'text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)]'
            }`}
          >
            {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={handleSubmit}
            disabled={disabled}
            aria-label="Send message"
            title="Send message"
            className="p-2.5 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] hover:opacity-95 text-white transition-opacity cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed shrink-0 shadow-sm"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

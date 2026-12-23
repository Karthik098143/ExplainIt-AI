import { BrainCircuit, FileUp, Sparkles } from 'lucide-react';
import { SuggestedPrompts } from './SuggestedPrompts';
import { EXPLANATION_MODES } from '../utils/constants';
import type { ExplanationMode } from '../types/chat';

interface WelcomeScreenProps {
  onSelectPrompt: (prompt: string) => void;
  selectedMode: ExplanationMode;
  onSelectMode: (mode: ExplanationMode) => void;
  onUploadPdfClick: () => void;
  onDropPdfFile: (file: File) => void;
}

export function WelcomeScreen({
  onSelectPrompt,
  selectedMode,
  onSelectMode,
  onUploadPdfClick,
  onDropPdfFile,
}: WelcomeScreenProps) {
  return (
    <div className="flex flex-col items-center justify-center min-h-full px-4 py-10 max-w-4xl mx-auto">
      <div className="flex items-center justify-center w-14 h-14 rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] text-white shadow-lg shadow-[#8B5CF6]/25 mb-6">
        <BrainCircuit className="w-8 h-8" />
      </div>

      <h1 className="text-2xl sm:text-4xl font-bold tracking-tight text-center text-[var(--text-main)] mb-3">
        Hello! I&apos;m ExplainIt AI.
      </h1>

      <p className="text-base sm:text-lg text-center text-[var(--text-muted)] max-w-xl mb-8">
        Your intelligent assistant for understanding anything, simply.
      </p>

      <div className="w-full max-w-4xl mb-8">
        <div className="flex items-center justify-center gap-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-subtle)] mb-3">
          <Sparkles className="w-3.5 h-3.5 text-[#8B5CF6]" />
          <span>Choose how you want to learn</span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
          {EXPLANATION_MODES.map((mode) => {
            const active = selectedMode === mode.id;
            return (
              <button
                key={mode.id}
                type="button"
                onClick={() => onSelectMode(mode.id)}
                className={`p-2.5 rounded-xl border text-left transition-all cursor-pointer ${
                  active
                    ? 'border-[#8B5CF6] bg-[#8B5CF6]/15 text-[var(--text-main)]'
                    : 'border-[var(--border-color)] bg-[var(--bg-card)] text-[var(--text-muted)] hover:border-[#8B5CF6]/40'
                }`}
              >
                <div className="text-xs font-semibold">{mode.shortLabel}</div>
                <div className="text-[11px] text-[var(--text-subtle)] line-clamp-2 mt-0.5">
                  {mode.description}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      <div className="w-full max-w-4xl space-y-6">
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const file = e.dataTransfer.files?.[0];
            if (file) onDropPdfFile(file);
          }}
          onClick={onUploadPdfClick}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              onUploadPdfClick();
            }
          }}
          className="flex flex-col sm:flex-row items-center justify-between gap-3 p-4 rounded-2xl border border-dashed border-[#8B5CF6]/45 bg-[#8B5CF6]/5 hover:bg-[#8B5CF6]/10 transition-colors cursor-pointer"
        >
          <div className="flex items-center gap-3 text-center sm:text-left">
            <div className="w-10 h-10 rounded-xl bg-[#8B5CF6]/15 text-[#8B5CF6] flex items-center justify-center shrink-0">
              <FileUp className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-semibold text-[var(--text-main)]">
                Upload or Drop a PDF Document
              </div>
              <div className="text-xs text-[var(--text-subtle)]">
                Generate Simple, Detailed, Chapter-wise summaries, Q&amp;A, Key Points, or ask questions about any page.
              </div>
            </div>
          </div>
          <span className="px-3.5 py-1.5 rounded-xl bg-[#8B5CF6] text-white text-xs font-semibold shrink-0">
            Choose PDF
          </span>
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-subtle)] mb-3 text-center">
            Try asking one of these
          </p>
          <SuggestedPrompts onSelectPrompt={onSelectPrompt} />
        </div>
      </div>
    </div>
  );
}

import { ArrowUpRight } from 'lucide-react';
import { SUGGESTED_PROMPTS } from '../utils/constants';

interface SuggestedPromptsProps {
  onSelectPrompt: (prompt: string) => void;
}

export function SuggestedPrompts({ onSelectPrompt }: SuggestedPromptsProps) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 w-full max-w-4xl">
      {SUGGESTED_PROMPTS.map((prompt) => (
        <button
          key={prompt}
          type="button"
          onClick={() => onSelectPrompt(prompt)}
          className="group flex items-start justify-between gap-3 p-4 rounded-2xl border border-[var(--border-color)] bg-[var(--bg-card)] hover:bg-[var(--bg-card-hover)] hover:border-[#8B5CF6]/50 text-left transition-all cursor-pointer shadow-sm"
        >
          <span className="text-sm font-medium text-[var(--text-main)] leading-snug">
            {prompt}
          </span>
          <ArrowUpRight className="w-4 h-4 text-[var(--text-subtle)] group-hover:text-[#8B5CF6] shrink-0 mt-0.5 transition-colors" />
        </button>
      ))}
    </div>
  );
}

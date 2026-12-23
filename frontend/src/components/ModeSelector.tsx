import { BookOpen, Code2, Footprints, Layers, Lightbulb, Sparkles } from 'lucide-react';
import type { ExplanationMode } from '../types/chat';
import { EXPLANATION_MODES } from '../utils/constants';

interface ModeSelectorProps {
  selectedMode: ExplanationMode;
  onChange: (mode: ExplanationMode) => void;
  disabled?: boolean;
}

const MODE_ICONS: Record<ExplanationMode, typeof Sparkles> = {
  simple: Sparkles,
  detailed: BookOpen,
  examples: Code2,
  analogy: Lightbulb,
  step_by_step: Footprints,
  summary: Layers,
};

export function ModeSelector({ selectedMode, onChange, disabled }: ModeSelectorProps) {
  return (
    <div className="flex flex-wrap items-center gap-1.5" role="radiogroup" aria-label="Explanation mode">
      {EXPLANATION_MODES.map((mode) => {
        const Icon = MODE_ICONS[mode.id];
        const active = selectedMode === mode.id;

        return (
          <button
            key={mode.id}
            type="button"
            disabled={disabled}
            onClick={() => onChange(mode.id)}
            title={mode.description}
            aria-checked={active}
            role="radio"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed border ${
              active
                ? 'bg-[#8B5CF6] text-white border-[#8B5CF6] shadow-sm shadow-[#8B5CF6]/25'
                : 'bg-[var(--bg-card)] text-[var(--text-muted)] border-[var(--border-color)] hover:text-[var(--text-main)] hover:border-[#8B5CF6]/50'
            }`}
          >
            <Icon className="w-3.5 h-3.5 shrink-0" />
            <span>{mode.shortLabel}</span>
          </button>
        );
      })}
    </div>
  );
}

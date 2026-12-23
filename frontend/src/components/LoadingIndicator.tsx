import { BrainCircuit } from 'lucide-react';

interface LoadingIndicatorProps {
  label?: string;
}

export function LoadingIndicator({ label = 'ExplainIt AI is thinking...' }: LoadingIndicatorProps) {
  return (
    <div className="flex items-start gap-3.5 max-w-3xl mx-auto w-full px-4 py-3">
      <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] flex items-center justify-center text-white shrink-0 shadow-sm">
        <BrainCircuit className="w-4 h-4" />
      </div>
      <div className="flex items-center gap-3 px-4 py-3 rounded-2xl bg-[var(--bg-card)] border border-[var(--border-color)]">
        <div className="flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-[#8B5CF6] animate-bounce [animation-delay:-0.3s]" />
          <span className="w-2 h-2 rounded-full bg-[#6366F1] animate-bounce [animation-delay:-0.15s]" />
          <span className="w-2 h-2 rounded-full bg-[#8B5CF6] animate-bounce" />
        </div>
        <span className="text-sm text-[var(--text-muted)]">{label}</span>
      </div>
    </div>
  );
}

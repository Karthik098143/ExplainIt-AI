import { ThumbsDown, ThumbsUp } from 'lucide-react';
import type { FeedbackRating } from '../types/chat';

interface FeedbackButtonsProps {
  messageId: number;
  currentRating: FeedbackRating | null;
  onRate: (messageId: number, rating: FeedbackRating) => void;
  disabled?: boolean;
}

export function FeedbackButtons({
  messageId,
  currentRating,
  onRate,
  disabled,
}: FeedbackButtonsProps) {
  return (
    <div className="inline-flex items-center gap-1" role="group" aria-label="Response feedback">
      <button
        type="button"
        disabled={disabled}
        onClick={() => onRate(messageId, 'helpful')}
        title="Helpful"
        aria-label="Mark response helpful"
        aria-pressed={currentRating === 'helpful'}
        className={`inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs transition-colors cursor-pointer disabled:opacity-50 ${
          currentRating === 'helpful'
            ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
            : 'text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] border border-transparent'
        }`}
      >
        <ThumbsUp className="w-3.5 h-3.5" />
        <span className="hidden sm:inline">Helpful</span>
      </button>

      <button
        type="button"
        disabled={disabled}
        onClick={() => onRate(messageId, 'not_helpful')}
        title="Not helpful"
        aria-label="Mark response not helpful"
        aria-pressed={currentRating === 'not_helpful'}
        className={`inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs transition-colors cursor-pointer disabled:opacity-50 ${
          currentRating === 'not_helpful'
            ? 'bg-rose-500/15 text-rose-400 border border-rose-500/30'
            : 'text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] border border-transparent'
        }`}
      >
        <ThumbsDown className="w-3.5 h-3.5" />
        <span className="hidden sm:inline">Not helpful</span>
      </button>
    </div>
  );
}

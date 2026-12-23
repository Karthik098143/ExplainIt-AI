import { useState } from 'react';
import { Check, Copy, Lightbulb, RefreshCw, ZoomIn } from 'lucide-react';
import type { FeedbackRating, UtilityAction } from '../types/chat';
import { FeedbackButtons } from './FeedbackButtons';

interface ResponseActionsProps {
  messageId: number;
  content: string;
  feedbackRating: FeedbackRating | null;
  onCopy: (content: string) => void;
  onRegenerate: (messageId: number) => void;
  onQuickFollowUp: (prompt: string, action: UtilityAction) => void;
  onFeedback: (messageId: number, rating: FeedbackRating) => void;
  disabled?: boolean;
}

export function ResponseActions({
  messageId,
  content,
  feedbackRating,
  onCopy,
  onRegenerate,
  onQuickFollowUp,
  onFeedback,
  disabled,
}: ResponseActionsProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    onCopy(content);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 pt-3 mt-3 border-t border-[var(--border-color)]">
      <div className="flex flex-wrap items-center gap-1">
        <button
          type="button"
          onClick={handleCopy}
          title="Copy response"
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] transition-colors cursor-pointer"
        >
          {copied ? (
            <Check className="w-3.5 h-3.5 text-emerald-400" />
          ) : (
            <Copy className="w-3.5 h-3.5" />
          )}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>

        <button
          type="button"
          disabled={disabled}
          onClick={() => onRegenerate(messageId)}
          title="Regenerate response"
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] transition-colors cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Regenerate</span>
        </button>

        <button
          type="button"
          disabled={disabled}
          onClick={() =>
            onQuickFollowUp('Please explain your previous answer further in more clarity.', 'explain_further')
          }
          title="Explain further"
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] transition-colors cursor-pointer disabled:opacity-50"
        >
          <ZoomIn className="w-3.5 h-3.5" />
          <span>Explain further</span>
        </button>

        <button
          type="button"
          disabled={disabled}
          onClick={() =>
            onQuickFollowUp('Give me another practical real-world example of this.', 'more_examples')
          }
          title="Give another example"
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] transition-colors cursor-pointer disabled:opacity-50"
        >
          <Lightbulb className="w-3.5 h-3.5" />
          <span>Another example</span>
        </button>
      </div>

      <FeedbackButtons
        messageId={messageId}
        currentRating={feedbackRating}
        onRate={onFeedback}
        disabled={disabled}
      />
    </div>
  );
}
